"""Personalized hairstyle recommendation endpoints."""
from __future__ import annotations

import uuid
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status

from app.database.mongo_store import db_manager, utcnow
from app.schemas.api_schemas import (
    JobState,
    RecommendationItem,
    RecommendationRequest,
    RecommendationsResponse,
)
from app.services.recommendation_engine import RecommendationEngine
from app.services.storage_service import StorageService
from app.utils.security import get_current_user

router = APIRouter(prefix="/recommendations", tags=["Recommendations"])


def _serialize_rec(doc: Dict[str, Any]) -> RecommendationItem:
    return RecommendationItem(
        id=doc["_id"],
        session_id=doc["session_id"],
        hairstyle_id=doc["hairstyle_id"],
        hairstyle_name=doc["hairstyle_name"],
        category=doc.get("category"),
        suitability_reason=doc["suitability_reason"],
        hair_length=doc["hair_length"],
        hair_texture=doc["hair_texture"],
        fade_type=doc.get("fade_type"),
        maintenance_level=doc["maintenance_level"],
        styling_instructions=doc["styling_instructions"],
        barber_instructions=doc["barber_instructions"],
        required_hair_growth=doc.get("required_hair_growth"),
        generation_prompt=doc["generation_prompt"],
        reference_image_url=doc.get("reference_image_url"),
        created_at=doc["created_at"],
    )


@router.post("/{session_id}", response_model=RecommendationsResponse)
async def create_recommendations(
    session_id: str,
    payload: RecommendationRequest = RecommendationRequest(),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    sessions_col = db_manager.collection("analysis_sessions")
    session = sessions_col.find_one({"_id": session_id})
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis session not found.")
    if session["user_id"] != current_user["_id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this session.")

    prefs = (
        payload.user_preferences.model_dump()
        if payload.user_preferences is not None
        else (session.get("user_preferences") or {})
    )
    sessions_col.update_one(
        {"_id": session_id},
        {
            "$set": {
                "user_preferences": prefs,
                "current_stage": "Finding matching hairstyles",
                "updated_at": utcnow(),
            }
        },
    )

    image_bytes = None
    mime_type = "image/jpeg"
    orig_asset = db_manager.collection("image_assets").find_one({"_id": session["original_image_asset_id"]})
    if orig_asset:
        try:
            image_bytes, mime_type = StorageService().load_image_bytes(
                asset_id=orig_asset["_id"],
                storage_backend=orig_asset.get("storage_backend", "local_private"),
                local_path=orig_asset.get("local_path"),
                cloudinary_public_id=orig_asset.get("cloudinary_public_id"),
            )
        except Exception:
            pass

    face_analysis = {
        "face_shape": session.get("face_shape") or "Oval",
        "uncertain": (session.get("face_shape_details") or {}).get("uncertain", False),
        "measurements": session.get("facial_measurements") or {},
    }
    hair_analysis = session.get("hair_analysis") or {}

    engine = RecommendationEngine()
    rec_result = await engine.recommend(
        face_analysis=face_analysis,
        hair_analysis=hair_analysis,
        user_preferences=prefs,
        image_bytes=image_bytes,
        mime_type=mime_type,
        count=payload.count,
        exclude_ids=payload.exclude_hairstyle_ids,
    )

    recs_col = db_manager.collection("recommendations")
    now = utcnow()
    saved_docs: List[Dict[str, Any]] = []
    for item in rec_result["recommendations"]:
        doc = {
            "_id": f"rec_{uuid.uuid4().hex[:16]}",
            "user_id": current_user["_id"],
            "session_id": session_id,
            "hairstyle_id": item["hairstyle_id"],
            "hairstyle_name": item["hairstyle_name"],
            "category": item.get("category"),
            "suitability_reason": item["suitability_reason"],
            "hair_length": item["hair_length"],
            "hair_texture": item["hair_texture"],
            "fade_type": item.get("fade_type"),
            "maintenance_level": item["maintenance_level"],
            "styling_instructions": item["styling_instructions"],
            "barber_instructions": item["barber_instructions"],
            "required_hair_growth": item.get("required_hair_growth"),
            "generation_prompt": item["generation_prompt"],
            "reference_image_url": item.get("reference_image_url"),
            "created_at": now,
        }
        recs_col.insert_one(doc)
        saved_docs.append(doc)

    sessions_col.update_one(
        {"_id": session_id},
        {"$set": {"current_stage": "Recommendations ready", "updated_at": utcnow()}},
    )

    return RecommendationsResponse(
        session_id=session_id,
        source=rec_result["source"],
        recommendations=[_serialize_rec(d) for d in saved_docs],
    )


@router.get("/{session_id}", response_model=RecommendationsResponse)
def get_recommendations(
    session_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    session = db_manager.collection("analysis_sessions").find_one({"_id": session_id})
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis session not found.")
    if session["user_id"] != current_user["_id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this session.")

    docs = list(db_manager.collection("recommendations").find({"session_id": session_id}).sort("created_at", 1))
    return RecommendationsResponse(
        session_id=session_id,
        source="persisted",
        recommendations=[_serialize_rec(d) for d in docs],
    )
