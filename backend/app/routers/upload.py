"""Image upload, authorized private image retrieval, and deletion endpoints."""
from __future__ import annotations

import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status

from app.config import settings
from app.database.mongo_store import db_manager, utcnow
from app.schemas.api_schemas import JobState, UploadResponse, UserPreferencesSchema
from app.services.face_detection import FaceDetectionService
from app.services.facial_landmarks import FacialLandmarkService
from app.services.image_preprocessing import ImageValidationError, validate_and_preprocess_image
from app.services.storage_service import StorageService
from app.utils.security import get_current_user, get_optional_user

router = APIRouter(prefix="/images", tags=["Images"])


@router.post("/upload", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_image(
    file: UploadFile = File(...),
    consent_confirmed: bool = Form(default=True),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """
    Upload a portrait photograph:
    - Validates consent, file size, actual magic bytes, integrity, EXIF orientation, blur, and lighting.
    - Enforces single detectable face rule (rejects 0 faces or multiple faces).
    - Stores the orientation-normalized original reference image privately and opens an analysis session.
    """
    if not consent_confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "CONSENT_REQUIRED",
                "message": "Please confirm that you have permission to upload and process this photograph.",
            },
        )

    raw_bytes = await file.read()
    try:
        bundle = validate_and_preprocess_image(raw_bytes)
    except ImageValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": exc.code, "message": str(exc), "guidance": exc.guidance},
        ) from exc

    landmark_svc = FacialLandmarkService()
    detector = FaceDetectionService(landmarker_model_path=landmark_svc.model_path)
    det = detector.detect(bundle.cv_bgr_image)
    if not det.is_valid:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": det.error_code or "FACE_VALIDATION_FAILED",
                "message": det.error_message or "Face validation failed.",
                "guidance": det.guidance,
            },
        )

    storage = StorageService()
    stored = storage.save_image(
        image_bytes=bundle.original_reference_bytes,
        folder="originals",
        mime_type=bundle.mime_type,
        owner_id=current_user["_id"],
    )

    now = utcnow()
    session_id = f"sess_{uuid.uuid4().hex[:16]}"
    db_manager.collection("image_assets").insert_one(
        {
            "_id": stored.asset_id,
            "user_id": current_user["_id"],
            "session_id": session_id,
            "folder": stored.folder,
            "storage_backend": stored.storage_backend,
            "local_path": stored.local_path,
            "cloudinary_public_id": stored.cloudinary_public_id,
            "mime_type": stored.mime_type,
            "size_bytes": stored.size_bytes,
            "width": bundle.width,
            "height": bundle.height,
            "created_at": now,
        }
    )

    default_prefs = current_user.get("preferences") or UserPreferencesSchema().model_dump()
    db_manager.collection("analysis_sessions").insert_one(
        {
            "_id": session_id,
            "user_id": current_user["_id"],
            "original_image_asset_id": stored.asset_id,
            "face_shape": None,
            "face_shape_details": {},
            "facial_measurements": {},
            "head_orientation": None,
            "overlay_landmarks": {},
            "hair_analysis": {},
            "user_preferences": default_prefs,
            "quality_warnings": bundle.quality.warnings,
            "analysis_status": JobState.PENDING.value,
            "generation_status": JobState.PENDING.value,
            "current_stage": "Photograph validated",
            "is_custom_session": False,
            "created_at": now,
            "updated_at": now,
        }
    )

    signed_url = storage.build_authorized_image_url(
        image_id=stored.asset_id,
        user_id=current_user["_id"],
        storage_backend=stored.storage_backend,
        cloudinary_public_id=stored.cloudinary_public_id,
    )

    return UploadResponse(
        session_id=session_id,
        image_id=stored.asset_id,
        image_url=signed_url,
        width=bundle.width,
        height=bundle.height,
        face_detected=True,
        quality_warnings=bundle.quality.warnings,
        analysis_status=JobState.PENDING.value,
        generation_status=JobState.PENDING.value,
    )


@router.get("/{image_id}")
def get_private_image(
    image_id: str,
    uid: Optional[str] = Query(default=None),
    exp: Optional[int] = Query(default=None),
    sig: Optional[str] = Query(default=None),
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_user),
):
    """
    Serve a private image asset ONLY if:
    - Authenticated owner requests it via JWT bearer token, OR
    - A valid, unexpired HMAC-signed short-lived URL token for the owner is supplied.
    """
    asset = db_manager.collection("image_assets").find_one({"_id": image_id})
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found.")

    storage = StorageService()
    authorized = False
    if current_user and asset["user_id"] == current_user["_id"]:
        authorized = True
    elif uid and exp and sig and uid == asset["user_id"]:
        authorized = storage.verify_signed_token(image_id, uid, exp, sig)

    if not authorized:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access this private photograph.",
        )

    try:
        data, mime = storage.load_image_bytes(
            asset_id=asset["_id"],
            storage_backend=asset.get("storage_backend", "local_private"),
            local_path=asset.get("local_path"),
            cloudinary_public_id=asset.get("cloudinary_public_id"),
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image file missing.") from exc

    return Response(
        content=data,
        media_type=mime,
        headers={"Cache-Control": "private, max-age=600"},
    )


@router.delete("/{image_id}")
def delete_private_image(
    image_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Delete a private image asset owned by the authenticated user."""
    asset = db_manager.collection("image_assets").find_one({"_id": image_id})
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found.")
    if asset["user_id"] != current_user["_id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to delete this image.")

    storage = StorageService()
    storage.delete_image(
        asset_id=asset["_id"],
        storage_backend=asset.get("storage_backend", "local_private"),
        local_path=asset.get("local_path"),
        cloudinary_public_id=asset.get("cloudinary_public_id"),
    )
    db_manager.collection("image_assets").delete_one({"_id": image_id})
    db_manager.collection("generated_images").delete_many({"image_asset_id": image_id})

    return {"message": "Photograph permanently deleted.", "image_id": image_id}
