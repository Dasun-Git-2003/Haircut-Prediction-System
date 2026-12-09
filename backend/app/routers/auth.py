"""Authentication, user profile, and account deletion endpoints."""
from __future__ import annotations

import uuid
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.config import settings
from app.database.mongo_store import db_manager, utcnow
from app.schemas.api_schemas import (
    AuthTokenResponse,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    UpdateProfileRequest,
    UserPreferencesSchema,
    UserResponse,
)
from app.services.storage_service import StorageService
from app.utils.security import (
    create_token,
    decode_token,
    get_current_user,
    hash_password,
    revoke_token_jti,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _serialize_user(doc: Dict[str, Any]) -> UserResponse:
    return UserResponse(
        id=doc["_id"],
        name=doc["name"],
        email=doc["email"],
        profile_image=doc.get("profile_image"),
        preferences=doc.get("preferences") or UserPreferencesSchema().model_dump(),
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest):
    users = db_manager.collection("users")
    email = payload.email.lower().strip()
    if users.find_one({"email": email}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    now = utcnow()
    user_id = f"usr_{uuid.uuid4().hex[:16]}"
    user_doc = {
        "_id": user_id,
        "name": payload.name.strip(),
        "email": email,
        "password_hash": hash_password(payload.password),
        "profile_image": None,
        "preferences": UserPreferencesSchema().model_dump(),
        "created_at": now,
        "updated_at": now,
    }
    users.insert_one(user_doc)

    access = create_token(user_id, token_type="access")
    refresh = create_token(user_id, token_type="refresh")

    return AuthTokenResponse(
        access_token=access["token"],
        refresh_token=refresh["token"],
        expires_in_minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES,
        user=_serialize_user(user_doc),
    )


@router.post("/login", response_model=AuthTokenResponse)
def login(payload: LoginRequest):
    users = db_manager.collection("users")
    email = payload.email.lower().strip()
    user = users.find_one({"email": email})
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    access = create_token(user["_id"], token_type="access")
    refresh = create_token(user["_id"], token_type="refresh")
    return AuthTokenResponse(
        access_token=access["token"],
        refresh_token=refresh["token"],
        expires_in_minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES,
        user=_serialize_user(user),
    )


@router.post("/refresh", response_model=AuthTokenResponse)
def refresh_tokens(payload: RefreshRequest):
    claims = decode_token(payload.refresh_token, expected_type="refresh")
    user_id = claims.get("sub")
    user = db_manager.collection("users").find_one({"_id": user_id})
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account no longer exists.")

    # Rotate refresh token by revoking old refresh JTI
    revoke_token_jti(claims.get("jti", ""), claims.get("exp"))

    access = create_token(user["_id"], token_type="access")
    refresh = create_token(user["_id"], token_type="refresh")
    return AuthTokenResponse(
        access_token=access["token"],
        refresh_token=refresh["token"],
        expires_in_minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES,
        user=_serialize_user(user),
    )


@router.post("/logout")
def logout(
    request: Request,
    payload: LogoutRequest = LogoutRequest(),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header.split(" ", 1)[1].strip()
        try:
            claims = decode_token(token)
            revoke_token_jti(claims.get("jti", ""), claims.get("exp"))
        except HTTPException:
            pass

    if payload.refresh_token:
        try:
            ref_claims = decode_token(payload.refresh_token, expected_type="refresh")
            revoke_token_jti(ref_claims.get("jti", ""), ref_claims.get("exp"))
        except HTTPException:
            pass

    return {"message": "Signed out successfully.", "user_id": current_user["_id"]}


@router.get("/me", response_model=UserResponse)
def get_me(current_user: Dict[str, Any] = Depends(get_current_user)):
    return _serialize_user(current_user)


@router.patch("/me", response_model=UserResponse)
def update_me(payload: UpdateProfileRequest, current_user: Dict[str, Any] = Depends(get_current_user)):
    updates: Dict[str, Any] = {"updated_at": utcnow()}
    if payload.name is not None:
        updates["name"] = payload.name.strip()
    if payload.preferences is not None:
        updates["preferences"] = payload.preferences.model_dump()

    db_manager.collection("users").update_one({"_id": current_user["_id"]}, {"$set": updates})
    updated = db_manager.collection("users").find_one({"_id": current_user["_id"]})
    return _serialize_user(updated)


@router.delete("/account")
def delete_account(current_user: Dict[str, Any] = Depends(get_current_user)):
    """Permanently delete user account, all analysis sessions, generated images, and private image files."""
    user_id = current_user["_id"]
    storage = StorageService()

    # Delete all private image assets owned by user
    assets = list(db_manager.collection("image_assets").find({"user_id": user_id}))
    for asset in assets:
        storage.delete_image(
            asset_id=asset["_id"],
            storage_backend=asset.get("storage_backend", "local_private"),
            local_path=asset.get("local_path"),
            cloudinary_public_id=asset.get("cloudinary_public_id"),
        )

    sessions = list(db_manager.collection("analysis_sessions").find({"user_id": user_id}))
    session_ids = [s["_id"] for s in sessions]

    if session_ids:
        db_manager.collection("recommendations").delete_many({"session_id": {"$in": session_ids}})
        db_manager.collection("generated_images").delete_many({"session_id": {"$in": session_ids}})
        db_manager.collection("generation_jobs").delete_many({"session_id": {"$in": session_ids}})

    db_manager.collection("analysis_sessions").delete_many({"user_id": user_id})
    db_manager.collection("saved_hairstyles").delete_many({"user_id": user_id})
    db_manager.collection("image_assets").delete_many({"user_id": user_id})
    db_manager.collection("users").delete_one({"_id": user_id})

    return {"message": "Account and all associated photographs and sessions have been permanently deleted."}
