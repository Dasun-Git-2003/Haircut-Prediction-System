"""Facial landmark analysis, face shape classification, and hair characteristics endpoints."""
from __future__ import annotations

import asyncio
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, status

from app.database.mongo_store import db_manager, utcnow
from app.schemas.api_schemas import AnalysisPatchRequest, AnalysisResponse, JobState
from app.services.face_classifier import FaceClassifierService
from app.services.face_detection import FaceDetectionService
from app.services.facial_landmarks import FacialLandmarkService
from app.services.hair_analysis import HairAnalysisService
from app.services.image_preprocessing import validate_and_preprocess_image
from app.services.storage_service import StorageService
from app.utils.security import get_current_user

router = APIRouter(prefix="/analysis", tags=["Facial Analysis"])


def _get_owned_session(session_id: str, user_id: str) -> Dict[str, Any]:
    session = db_manager.collection("analysis_sessions").find_one({"_id": session_id})
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis session not found.")
    if session["user_id"] != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this session.")
    return session


def _serialize_analysis(session: Dict[str, Any], user_id: str) -> AnalysisResponse:
    storage = StorageService()
    orig_id = session["original_image_asset_id"]
    asset = db_manager.collection("image_assets").find_one({"_id": orig_id}) or {}
    signed_url = storage.build_authorized_image_url(
        image_id=orig_id,
        user_id=user_id,
        storage_backend=asset.get("storage_backend", "local_private"),
        cloudinary_public_id=asset.get("cloudinary_public_id"),
    )
    return AnalysisResponse(
        session_id=session["_id"],
        original_image_id=orig_id,
        original_image_url=signed_url,
        face_shape=session.get("face_shape"),
        face_shape_details=session.get("face_shape_details") or {},
        facial_measurements=session.get("facial_measurements") or {},
        head_orientation=session.get("head_orientation"),
        overlay_landmarks=session.get("overlay_landmarks") or {},
        hair_analysis=session.get("hair_analysis") or {},
        user_preferences=session.get("user_preferences") or {},
        analysis_status=session.get("analysis_status", JobState.PENDING.value),
        generation_status=session.get("generation_status", JobState.PENDING.value),
        warnings=session.get("quality_warnings") or [],
        created_at=session["created_at"],
        updated_at=session["updated_at"],
    )


@router.post("/{session_id}", response_model=AnalysisResponse)
async def run_analysis(
    session_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Run MediaPipe facial landmark analysis, face shape classification, and hair characteristics analysis."""
    session = _get_owned_session(session_id, current_user["_id"])
    sessions_col = db_manager.collection("analysis_sessions")
    sessions_col.update_one(
        {"_id": session_id},
        {"$set": {"analysis_status": JobState.ANALYZING.value, "current_stage": "Detecting facial landmarks", "updated_at": utcnow()}},
    )

    orig_asset = db_manager.collection("image_assets").find_one({"_id": session["original_image_asset_id"]})
    if not orig_asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Original image asset not found.")

    storage = StorageService()
    raw_bytes, mime_type = storage.load_image_bytes(
        asset_id=orig_asset["_id"],
        storage_backend=orig_asset.get("storage_backend", "local_private"),
        local_path=orig_asset.get("local_path"),
        cloudinary_public_id=orig_asset.get("cloudinary_public_id"),
    )

    bundle = validate_and_preprocess_image(raw_bytes, enforce_quality_gates=False)
    landmark_svc = FacialLandmarkService()
    detector = FaceDetectionService(landmarker_model_path=landmark_svc.model_path)
    det = await asyncio.to_thread(detector.detect, bundle.cv_bgr_image)
    if not det.is_valid:
        sessions_col.update_one(
            {"_id": session_id},
            {"$set": {"analysis_status": JobState.FAILED.value, "updated_at": utcnow()}},
        )
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": det.error_code, "message": det.error_message, "guidance": det.guidance},
        )

    lm_res = await asyncio.to_thread(landmark_svc.extract, bundle.cv_bgr_image, det.primary_box)
    if not lm_res.is_valid:
        sessions_col.update_one(
            {"_id": session_id},
            {"$set": {"analysis_status": JobState.FAILED.value, "updated_at": utcnow()}},
        )
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "LANDMARK_EXTRACTION_FAILED", "message": lm_res.error_message},
        )

    classifier = FaceClassifierService()
    face_cls = classifier.classify(
        measurements=lm_res.measurements,
        feature_vector=lm_res.normalized_vector,
        head_rotation_uncertain=bool(lm_res.head_orientation and lm_res.head_orientation.extreme_rotation),
    )

    hair_svc = HairAnalysisService()
    hair_info = await hair_svc.analyze(
        image_bytes=bundle.ai_ready_bytes,
        mime_type=mime_type,
        cv_bgr_image=bundle.cv_bgr_image,
    )

    warnings = list(session.get("quality_warnings") or [])
    for w in lm_res.warnings:
        if w not in warnings:
            warnings.append(w)

    now = utcnow()
    sessions_col.update_one(
        {"_id": session_id},
        {
            "$set": {
                "face_shape": face_cls.face_shape,
                "face_shape_details": face_cls.to_dict(),
                "facial_measurements": lm_res.measurements,
                "head_orientation": lm_res.head_orientation.to_dict() if lm_res.head_orientation else None,
                "overlay_landmarks": lm_res.overlay_landmarks,
                "hair_analysis": hair_info,
                "quality_warnings": warnings,
                "analysis_status": JobState.COMPLETED.value,
                "current_stage": "Facial and hair analysis complete",
                "updated_at": now,
            }
        },
    )
    updated = sessions_col.find_one({"_id": session_id})
    return _serialize_analysis(updated, current_user["_id"])


@router.get("/{session_id}", response_model=AnalysisResponse)
def get_analysis(
    session_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    session = _get_owned_session(session_id, current_user["_id"])
    return _serialize_analysis(session, current_user["_id"])


@router.patch("/{session_id}", response_model=AnalysisResponse)
def patch_analysis(
    session_id: str,
    payload: AnalysisPatchRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Allow users to manually correct estimated face shape, hair characteristics, and save preferences."""
    session = _get_owned_session(session_id, current_user["_id"])
    updates: Dict[str, Any] = {"updated_at": utcnow()}

    if payload.face_shape is not None:
        details = dict(session.get("face_shape_details") or {})
        details["face_shape"] = payload.face_shape
        details["user_corrected"] = True
        details["uncertain"] = False
        updates["face_shape"] = payload.face_shape
        updates["face_shape_details"] = details

    if payload.hair_analysis is not None:
        merged_hair = dict(session.get("hair_analysis") or {})
        merged_hair.update(payload.hair_analysis)
        merged_hair["user_corrected"] = True
        updates["hair_analysis"] = merged_hair

    if payload.user_preferences is not None:
        updates["user_preferences"] = payload.user_preferences.model_dump()

    db_manager.collection("analysis_sessions").update_one({"_id": session_id}, {"$set": updates})
    updated = db_manager.collection("analysis_sessions").find_one({"_id": session_id})
    return _serialize_analysis(updated, current_user["_id"])
