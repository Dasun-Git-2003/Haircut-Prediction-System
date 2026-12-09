"""User analysis history, dashboard metrics, and saved hairstyles (favorites) endpoints."""
from __future__ import annotations

import uuid
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status

from app.database.mongo_store import db_manager, utcnow
from app.schemas.api_schemas import CreateFavoriteRequest, FavoriteItem, JobState
from app.services.storage_service import StorageService
from app.utils.security import get_current_user

history_router = APIRouter(prefix="/history", tags=["History"])
favorites_router = APIRouter(prefix="/favorites", tags=["Favorites"])


def _signed_url_for_asset(asset_id: str, user_id: str, storage: StorageService) -> str:
    asset = db_manager.collection("image_assets").find_one({"_id": asset_id}) or {}
    return storage.build_authorized_image_url(
        image_id=asset_id,
        user_id=user_id,
        storage_backend=asset.get("storage_backend", "local_private"),
        cloudinary_public_id=asset.get("cloudinary_public_id"),
    )


@history_router.get("")
def get_history(current_user: Dict[str, Any] = Depends(get_current_user)):
    """Return user's previous analysis sessions plus real aggregated dashboard counts."""
    user_id = current_user["_id"]
    storage = StorageService()

    sessions = list(
        db_manager.collection("analysis_sessions").find({"user_id": user_id}).sort("created_at", -1)
    )
    total_generated = 0
    items: List[Dict[str, Any]] = []

    for s in sessions:
        sid = s["_id"]
        orig_url = _signed_url_for_asset(s["original_image_asset_id"], user_id, storage)
        gen_docs = list(
            db_manager.collection("generated_images")
            .find({"session_id": sid, "generation_status": JobState.COMPLETED.value})
            .sort("created_at", -1)
        )
        # Deduplicate per recommendation
        seen_rec = set()
        thumbnails = []
        for g in gen_docs:
            if g["recommendation_id"] in seen_rec or not g.get("image_asset_id"):
                continue
            seen_rec.add(g["recommendation_id"])
            thumbnails.append(
                {
                    "id": g["_id"],
                    "hairstyle_name": g.get("hairstyle_name", "Style"),
                    "image_url": _signed_url_for_asset(g["image_asset_id"], user_id, storage),
                    "is_mock": bool(g.get("is_mock", False)),
                }
            )
        total_generated += len(thumbnails)
        items.append(
            {
                "session_id": sid,
                "original_image_url": orig_url,
                "generated_thumbnails": thumbnails,
                "generated_count": len(thumbnails),
                "face_shape": s.get("face_shape"),
                "hair_type": (s.get("hair_analysis") or {}).get("hair_type"),
                "analysis_status": s.get("analysis_status"),
                "generation_status": s.get("generation_status"),
                "is_custom_session": bool(s.get("is_custom_session", False)),
                "created_at": s["created_at"],
                "updated_at": s["updated_at"],
            }
        )

    total_saved = db_manager.collection("saved_hairstyles").count_documents({"user_id": user_id})

    return {
        "stats": {
            "total_sessions": len(sessions),
            "total_generated_hairstyles": total_generated,
            "total_saved_hairstyles": total_saved,
        },
        "sessions": items,
    }


@history_router.get("/{session_id}")
def get_history_session(session_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    session = db_manager.collection("analysis_sessions").find_one({"_id": session_id})
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    if session["user_id"] != current_user["_id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this session.")

    from app.routers.generation import get_session_results
    return get_session_results(session_id=session_id, current_user=current_user)


@history_router.delete("/{session_id}")
def delete_history_session(session_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Delete an entire session along with its recommendations, jobs, generated images, and private files."""
    session = db_manager.collection("analysis_sessions").find_one({"_id": session_id})
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    if session["user_id"] != current_user["_id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to delete this session.")

    storage = StorageService()
    assets = list(db_manager.collection("image_assets").find({"session_id": session_id, "user_id": current_user["_id"]}))
    for asset in assets:
        storage.delete_image(
            asset_id=asset["_id"],
            storage_backend=asset.get("storage_backend", "local_private"),
            local_path=asset.get("local_path"),
            cloudinary_public_id=asset.get("cloudinary_public_id"),
        )

    gen_ids = [g["_id"] for g in db_manager.collection("generated_images").find({"session_id": session_id})]
    if gen_ids:
        db_manager.collection("saved_hairstyles").delete_many({"generated_image_id": {"$in": gen_ids}})

    db_manager.collection("image_assets").delete_many({"session_id": session_id, "user_id": current_user["_id"]})
    db_manager.collection("recommendations").delete_many({"session_id": session_id})
    db_manager.collection("generated_images").delete_many({"session_id": session_id})
    db_manager.collection("generation_jobs").delete_many({"session_id": session_id})
    db_manager.collection("analysis_sessions").delete_one({"_id": session_id})

    return {"message": "Session and all associated photographs permanently deleted.", "session_id": session_id}


# ---- Favorites Endpoints ----

@favorites_router.post("", response_model=FavoriteItem, status_code=status.HTTP_201_CREATED)
def add_favorite(payload: CreateFavoriteRequest, current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["_id"]
    gen_doc = db_manager.collection("generated_images").find_one({"_id": payload.generated_image_id})
    if not gen_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Generated hairstyle image not found.")

    session = db_manager.collection("analysis_sessions").find_one({"_id": gen_doc["session_id"]})
    if not session or session["user_id"] != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to save this hairstyle.")

    fav_col = db_manager.collection("saved_hairstyles")
    existing = fav_col.find_one({"user_id": user_id, "generated_image_id": gen_doc["_id"]})
    storage = StorageService()
    img_url = _signed_url_for_asset(gen_doc["image_asset_id"], user_id, storage) if gen_doc.get("image_asset_id") else None
    orig_url = _signed_url_for_asset(session["original_image_asset_id"], user_id, storage)

    if existing:
        return FavoriteItem(
            id=existing["_id"],
            user_id=user_id,
            generated_image_id=gen_doc["_id"],
            session_id=session["_id"],
            hairstyle_name=gen_doc.get("hairstyle_name"),
            image_url=img_url,
            original_image_url=orig_url,
            is_mock=bool(gen_doc.get("is_mock", False)),
            created_at=existing["created_at"],
        )

    fav_doc = {
        "_id": f"fav_{uuid.uuid4().hex[:16]}",
        "user_id": user_id,
        "generated_image_id": gen_doc["_id"],
        "created_at": utcnow(),
    }
    fav_col.insert_one(fav_doc)

    return FavoriteItem(
        id=fav_doc["_id"],
        user_id=user_id,
        generated_image_id=gen_doc["_id"],
        session_id=session["_id"],
        hairstyle_name=gen_doc.get("hairstyle_name"),
        image_url=img_url,
        original_image_url=orig_url,
        is_mock=bool(gen_doc.get("is_mock", False)),
        created_at=fav_doc["created_at"],
    )


@favorites_router.get("", response_model=List[FavoriteItem])
def list_favorites(current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["_id"]
    storage = StorageService()
    favs = list(db_manager.collection("saved_hairstyles").find({"user_id": user_id}).sort("created_at", -1))

    out: List[FavoriteItem] = []
    for fav in favs:
        gen_doc = db_manager.collection("generated_images").find_one({"_id": fav["generated_image_id"]})
        if not gen_doc:
            continue
        session = db_manager.collection("analysis_sessions").find_one({"_id": gen_doc["session_id"]})
        img_url = _signed_url_for_asset(gen_doc["image_asset_id"], user_id, storage) if gen_doc.get("image_asset_id") else None
        orig_url = _signed_url_for_asset(session["original_image_asset_id"], user_id, storage) if session else None
        out.append(
            FavoriteItem(
                id=fav["_id"],
                user_id=user_id,
                generated_image_id=gen_doc["_id"],
                session_id=gen_doc["session_id"],
                hairstyle_name=gen_doc.get("hairstyle_name"),
                image_url=img_url,
                original_image_url=orig_url,
                is_mock=bool(gen_doc.get("is_mock", False)),
                created_at=fav["created_at"],
            )
        )
    return out


@favorites_router.delete("/{favorite_id}")
def delete_favorite(favorite_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    fav_col = db_manager.collection("saved_hairstyles")
    fav = fav_col.find_one({"_id": favorite_id})
    if not fav:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved hairstyle not found.")
    if fav["user_id"] != current_user["_id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to delete this favorite.")

    fav_col.delete_one({"_id": favorite_id})
    return {"message": "Removed from saved hairstyles.", "id": favorite_id}
