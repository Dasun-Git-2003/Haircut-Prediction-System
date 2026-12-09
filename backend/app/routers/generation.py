"""Asynchronous virtual try-on generation, custom try-on, status polling, retry, and results endpoints."""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status

from app.config import settings
from app.database.mongo_store import db_manager, utcnow
from app.schemas.api_schemas import (
    GeneratedImageItem,
    GenerateMoreRequest,
    GenerationAcceptedResponse,
    GenerationStatusResponse,
    JobState,
    JobStatusItem,
    RetryGenerationRequest,
    StartGenerationRequest,
    UserPreferencesSchema,
)
from app.services.face_detection import FaceDetectionService
from app.services.facial_landmarks import FacialLandmarkService
from app.services.image_preprocessing import ImageValidationError, validate_and_preprocess_image
from app.services.recommendation_engine import RecommendationEngine
from app.services.storage_service import StorageService
from app.utils.security import get_current_user
from app.workers.job_runner import job_manager

generation_router = APIRouter(prefix="/generation", tags=["Virtual Try-On Generation"])
results_router = APIRouter(prefix="/results", tags=["Results"])


def _get_owned_session(session_id: str, user_id: str) -> Dict[str, Any]:
    session = db_manager.collection("analysis_sessions").find_one({"_id": session_id})
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis session not found.")
    if session["user_id"] != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this session.")
    return session


def _build_generated_image_items(session_id: str, user_id: str) -> List[GeneratedImageItem]:
    storage = StorageService()
    gen_docs = list(db_manager.collection("generated_images").find({"session_id": session_id}).sort("created_at", -1))
    saved_docs = list(db_manager.collection("saved_hairstyles").find({"user_id": user_id}))
    saved_map = {s["generated_image_id"]: s["_id"] for s in saved_docs}

    # Keep latest record per recommendation_id (prefer COMPLETED over earlier FAILED attempts)
    best_by_rec: Dict[str, Dict[str, Any]] = {}
    for doc in gen_docs:
        rid = doc["recommendation_id"]
        if rid not in best_by_rec:
            best_by_rec[rid] = doc
        elif best_by_rec[rid]["generation_status"] != JobState.COMPLETED.value and doc["generation_status"] == JobState.COMPLETED.value:
            best_by_rec[rid] = doc

    items: List[GeneratedImageItem] = []
    for doc in best_by_rec.values():
        asset_id = doc.get("image_asset_id")
        img_url = None
        if asset_id:
            asset = db_manager.collection("image_assets").find_one({"_id": asset_id}) or {}
            img_url = storage.build_authorized_image_url(
                image_id=asset_id,
                user_id=user_id,
                storage_backend=asset.get("storage_backend", "local_private"),
                cloudinary_public_id=asset.get("cloudinary_public_id"),
            )
        fav_id = saved_map.get(doc["_id"])
        items.append(
            GeneratedImageItem(
                id=doc["_id"],
                session_id=doc["session_id"],
                recommendation_id=doc["recommendation_id"],
                hairstyle_id=doc.get("hairstyle_id"),
                hairstyle_name=doc.get("hairstyle_name", "Style"),
                image_asset_id=asset_id,
                image_url=img_url,
                provider=doc.get("provider", settings.IMAGE_GENERATION_PROVIDER),
                model_name=doc.get("model_name", ""),
                generation_status=JobState(doc.get("generation_status", JobState.PENDING.value)),
                generation_duration=doc.get("generation_duration"),
                quality_validation=doc.get("quality_validation") or {},
                is_mock=bool(doc.get("is_mock", False)),
                is_saved=bool(fav_id),
                favorite_id=fav_id,
                error_message=doc.get("error_message"),
                created_at=doc["created_at"],
            )
        )
    return items


@generation_router.post(
    "/custom",
    response_model=GenerationAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_custom_tryon(
    prompt: str = Form(..., min_length=3, max_length=600),
    hairstyle_name: str = Form(default="Custom Hairstyle"),
    hair_length: str = Form(default="Keep current length"),
    hair_colour: str = Form(default="Keep original colour"),
    fade_type: str = Form(default="None"),
    hair_texture: str = Form(default="Keep natural texture"),
    session_id: Optional[str] = Form(default=None),
    consent_confirmed: bool = Form(default=True),
    original_photo: Optional[UploadFile] = File(default=None),
    reference_photo: Optional[UploadFile] = File(default=None),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """
    Apply a custom hairstyle described by a text prompt (and optional hairstyle reference photo)
    strictly onto the user's ORIGINAL portrait photograph.
    """
    storage = StorageService()
    now = utcnow()
    user_id = current_user["_id"]

    if session_id:
        session = _get_owned_session(session_id, user_id)
        target_session_id = session["_id"]
    elif original_photo is not None:
        if not consent_confirmed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please confirm permission to process this photograph.",
            )
        raw_bytes = await original_photo.read()
        try:
            bundle = validate_and_preprocess_image(raw_bytes)
        except ImageValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"code": exc.code, "message": str(exc), "guidance": exc.guidance},
            ) from exc

        lm_svc = FacialLandmarkService()
        det = FaceDetectionService(landmarker_model_path=lm_svc.model_path).detect(bundle.cv_bgr_image)
        if not det.is_valid:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={"code": det.error_code, "message": det.error_message, "guidance": det.guidance},
            )

        stored_orig = storage.save_image(
            image_bytes=bundle.original_reference_bytes,
            folder="originals",
            mime_type=bundle.mime_type,
            owner_id=user_id,
        )
        target_session_id = f"sess_{uuid.uuid4().hex[:16]}"
        db_manager.collection("image_assets").insert_one(
            {
                "_id": stored_orig.asset_id,
                "user_id": user_id,
                "session_id": target_session_id,
                "folder": stored_orig.folder,
                "storage_backend": stored_orig.storage_backend,
                "local_path": stored_orig.local_path,
                "cloudinary_public_id": stored_orig.cloudinary_public_id,
                "mime_type": stored_orig.mime_type,
                "size_bytes": stored_orig.size_bytes,
                "created_at": now,
            }
        )
        db_manager.collection("analysis_sessions").insert_one(
            {
                "_id": target_session_id,
                "user_id": user_id,
                "original_image_asset_id": stored_orig.asset_id,
                "face_shape": None,
                "face_shape_details": {},
                "facial_measurements": {},
                "head_orientation": None,
                "overlay_landmarks": {},
                "hair_analysis": {},
                "user_preferences": UserPreferencesSchema(
                    hair_colour=hair_colour,
                    hair_texture=hair_texture,
                    preferred_length=hair_length,
                ).model_dump(),
                "quality_warnings": bundle.quality.warnings,
                "analysis_status": JobState.COMPLETED.value,
                "generation_status": JobState.PENDING.value,
                "current_stage": "Custom try-on queued",
                "is_custom_session": True,
                "created_at": now,
                "updated_at": now,
            }
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide either an existing session_id or an original_photo upload.",
        )

    # Optional hairstyle reference photograph (used ONLY for hairstyle guidance, never identity)
    ref_asset_id: Optional[str] = None
    if reference_photo is not None:
        ref_raw = await reference_photo.read()
        try:
            ref_bundle = validate_and_preprocess_image(ref_raw, enforce_quality_gates=False)
        except ImageValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"code": exc.code, "message": f"Invalid reference image: {exc}"},
            ) from exc
        stored_ref = storage.save_image(
            image_bytes=ref_bundle.ai_ready_bytes,
            folder="references",
            mime_type=ref_bundle.mime_type,
            owner_id=user_id,
        )
        ref_asset_id = stored_ref.asset_id
        db_manager.collection("image_assets").insert_one(
            {
                "_id": stored_ref.asset_id,
                "user_id": user_id,
                "session_id": target_session_id,
                "folder": stored_ref.folder,
                "storage_backend": stored_ref.storage_backend,
                "local_path": stored_ref.local_path,
                "cloudinary_public_id": stored_ref.cloudinary_public_id,
                "mime_type": stored_ref.mime_type,
                "size_bytes": stored_ref.size_bytes,
                "created_at": now,
            }
        )

    rec_doc = {
        "_id": f"rec_{uuid.uuid4().hex[:16]}",
        "user_id": user_id,
        "session_id": target_session_id,
        "hairstyle_id": "CUSTOM",
        "hairstyle_name": hairstyle_name.strip() or "Custom Hairstyle",
        "category": "Custom",
        "suitability_reason": f"Custom virtual try-on requested by user: {prompt.strip()}",
        "hair_length": hair_length,
        "hair_texture": hair_texture,
        "hair_colour": hair_colour,
        "fade_type": fade_type,
        "maintenance_level": "Medium",
        "styling_instructions": "Consult your stylist with the generated preview to tailor products to your hair texture.",
        "barber_instructions": f"Show this generated virtual try-on preview and request: {prompt.strip()}",
        "required_hair_growth": None,
        "generation_prompt": prompt.strip(),
        "reference_image_url": None,
        "created_at": now,
    }
    db_manager.collection("recommendations").insert_one(rec_doc)

    job_ids = job_manager.enqueue_session_jobs(
        user_id=user_id,
        session_id=target_session_id,
        recommendation_docs=[rec_doc],
        reference_asset_id=ref_asset_id,
    )

    return GenerationAcceptedResponse(
        session_id=target_session_id,
        status=JobState.GENERATING,
        job_ids=job_ids,
        message="Custom virtual try-on generation started.",
    )


@generation_router.post(
    "/jobs/{job_id}/cancel",
)
def cancel_generation_job(
    job_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    try:
        updated = job_manager.cancel_job(job_id, current_user["_id"])
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return {"job_id": updated["_id"], "status": updated["status"], "session_id": updated["session_id"]}


@generation_router.post(
    "/{session_id}",
    response_model=GenerationAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_generation(
    session_id: str,
    payload: StartGenerationRequest = StartGenerationRequest(),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """
    Start asynchronous virtual try-on generation for at least MIN_GENERATED_IMAGES (2+) distinct hairstyles.
    Always uses the original uploaded photograph independently for each hairstyle.
    """
    session = _get_owned_session(session_id, current_user["_id"])
    recs_col = db_manager.collection("recommendations")
    recs = list(recs_col.find({"session_id": session_id}).sort("created_at", 1))

    # If user picked explicit hairstyle_ids from Explore gallery, create recommendation docs for them
    if payload.hairstyle_ids:
        engine = RecommendationEngine()
        now = utcnow()
        selected_recs = []
        for hid in payload.hairstyle_ids:
            existing = next((r for r in recs if r.get("hairstyle_id") == hid), None)
            if existing:
                selected_recs.append(existing)
                continue
            kb = engine.get_hairstyle_by_id(hid)
            if not kb:
                raise HTTPException(status_code=404, detail=f"Unknown hairstyle_id '{hid}'.")
            doc = {
                "_id": f"rec_{uuid.uuid4().hex[:16]}",
                "user_id": current_user["_id"],
                "session_id": session_id,
                "hairstyle_id": kb["id"],
                "hairstyle_name": kb["name"],
                "category": kb.get("category"),
                "suitability_reason": kb["description"],
                "hair_length": kb["hair_length"],
                "hair_texture": (session.get("hair_analysis") or {}).get("hair_type") or "Natural",
                "fade_type": kb.get("fade_type"),
                "maintenance_level": kb["maintenance"],
                "styling_instructions": kb["styling_instructions"],
                "barber_instructions": kb["barber_instructions"],
                "required_hair_growth": None,
                "generation_prompt": kb["generation_prompt"],
                "reference_image_url": kb.get("reference_image_url"),
                "created_at": now,
            }
            recs_col.insert_one(doc)
            selected_recs.append(doc)
        recs = selected_recs
    elif payload.recommendation_ids:
        id_set = set(payload.recommendation_ids)
        recs = [r for r in recs if r["_id"] in id_set]

    if not recs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No recommendations found for this session. Generate recommendations first.",
        )

    if len(recs) < settings.MIN_GENERATED_IMAGES and not payload.hairstyle_ids and not payload.recommendation_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"At least {settings.MIN_GENERATED_IMAGES} distinct recommendations are required.",
        )

    job_ids = job_manager.enqueue_session_jobs(
        user_id=current_user["_id"],
        session_id=session_id,
        recommendation_docs=recs,
    )

    return GenerationAcceptedResponse(
        session_id=session_id,
        status=JobState.GENERATING,
        job_ids=job_ids,
        message=f"Queued {len(job_ids)} independent virtual try-on generation job(s).",
    )


@generation_router.get("/{session_id}/status", response_model=GenerationStatusResponse)
def get_generation_status(
    session_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    session = _get_owned_session(session_id, current_user["_id"])
    jobs = list(db_manager.collection("generation_jobs").find({"session_id": session_id}).sort("created_at", 1))

    # Latest job per recommendation
    latest_by_rec: Dict[str, Dict[str, Any]] = {}
    for j in jobs:
        latest_by_rec[j["recommendation_id"]] = j

    job_items = [
        JobStatusItem(
            job_id=j["_id"],
            recommendation_id=j["recommendation_id"],
            hairstyle_name=j.get("hairstyle_name"),
            status=JobState(j["status"]),
            retry_count=j.get("retry_count", 0),
            error_message=j.get("error_message"),
            started_at=j.get("started_at"),
            completed_at=j.get("completed_at"),
        )
        for j in latest_by_rec.values()
    ]

    completed_count = sum(1 for j in job_items if j.status == JobState.COMPLETED)
    failed_count = sum(1 for j in job_items if j.status in (JobState.FAILED, JobState.CANCELLED))
    pending_count = sum(
        1 for j in job_items if j.status in (JobState.PENDING, JobState.GENERATING, JobState.VALIDATING)
    )

    gen_items = _build_generated_image_items(session_id, current_user["_id"])

    return GenerationStatusResponse(
        session_id=session_id,
        generation_status=JobState(session.get("generation_status", JobState.PENDING.value)),
        current_stage=session.get("current_stage", "Pending"),
        total_jobs=len(job_items),
        completed_count=completed_count,
        failed_count=failed_count,
        pending_count=pending_count,
        min_required_images=1 if session.get("is_custom_session") else settings.MIN_GENERATED_IMAGES,
        ai_mode=settings.AI_MODE,
        jobs=job_items,
        generated_images=gen_items,
    )


@generation_router.post(
    "/{session_id}/retry",
    response_model=GenerationAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def retry_failed_generations(
    session_id: str,
    payload: RetryGenerationRequest = RetryGenerationRequest(),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """
    Retry failed (or specifically selected) hairstyle generations independently without regenerating
    already-successful hairstyles.
    """
    _get_owned_session(session_id, current_user["_id"])
    recs = list(db_manager.collection("recommendations").find({"session_id": session_id}))
    rec_by_id = {r["_id"]: r for r in recs}

    if payload.recommendation_ids:
        target_recs = [rec_by_id[rid] for rid in payload.recommendation_ids if rid in rec_by_id]
    else:
        completed_rec_ids = {
            img["recommendation_id"]
            for img in db_manager.collection("generated_images").find(
                {"session_id": session_id, "generation_status": JobState.COMPLETED.value}
            )
            if img.get("image_asset_id")
        }
        target_recs = [r for r in recs if r["_id"] not in completed_rec_ids]

    if not target_recs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No failed or selected hairstyles require retry.",
        )

    job_ids = job_manager.enqueue_session_jobs(
        user_id=current_user["_id"],
        session_id=session_id,
        recommendation_docs=target_recs,
    )

    return GenerationAcceptedResponse(
        session_id=session_id,
        status=JobState.GENERATING,
        job_ids=job_ids,
        message=f"Retrying {len(job_ids)} hairstyle generation(s).",
    )


@generation_router.post(
    "/{session_id}/more",
    response_model=GenerationAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def generate_more_hairstyles(
    session_id: str,
    payload: GenerateMoreRequest = GenerateMoreRequest(),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Generate additional distinct hairstyles for an existing session using the original portrait."""
    session = _get_owned_session(session_id, current_user["_id"])
    recs_col = db_manager.collection("recommendations")
    existing_recs = list(recs_col.find({"session_id": session_id}))
    existing_hs_ids = [r["hairstyle_id"] for r in existing_recs if r.get("hairstyle_id")]

    engine = RecommendationEngine()
    now = utcnow()
    new_recs: List[Dict[str, Any]] = []

    if payload.hairstyle_id:
        kb = engine.get_hairstyle_by_id(payload.hairstyle_id)
        if not kb:
            raise HTTPException(status_code=404, detail=f"Hairstyle '{payload.hairstyle_id}' not found.")
        doc = {
            "_id": f"rec_{uuid.uuid4().hex[:16]}",
            "user_id": current_user["_id"],
            "session_id": session_id,
            "hairstyle_id": kb["id"],
            "hairstyle_name": kb["name"],
            "category": kb.get("category"),
            "suitability_reason": kb["description"],
            "hair_length": kb["hair_length"],
            "hair_texture": (session.get("hair_analysis") or {}).get("hair_type") or "Natural",
            "fade_type": kb.get("fade_type"),
            "maintenance_level": kb["maintenance"],
            "styling_instructions": kb["styling_instructions"],
            "barber_instructions": kb["barber_instructions"],
            "required_hair_growth": None,
            "generation_prompt": kb["generation_prompt"],
            "reference_image_url": kb.get("reference_image_url"),
            "created_at": now,
        }
        recs_col.insert_one(doc)
        new_recs.append(doc)
    else:
        prefs = (
            payload.user_preferences.model_dump()
            if payload.user_preferences
            else (session.get("user_preferences") or {})
        )
        orig_asset = db_manager.collection("image_assets").find_one({"_id": session["original_image_asset_id"]})
        image_bytes, mime_type = None, "image/jpeg"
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

        res = await engine.recommend(
            face_analysis={
                "face_shape": session.get("face_shape") or "Oval",
                "measurements": session.get("facial_measurements") or {},
            },
            hair_analysis=session.get("hair_analysis") or {},
            user_preferences=prefs,
            image_bytes=image_bytes,
            mime_type=mime_type,
            count=max(2, payload.count),
            exclude_ids=existing_hs_ids,
        )
        for item in res["recommendations"][: payload.count]:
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
            new_recs.append(doc)

    job_ids = job_manager.enqueue_session_jobs(
        user_id=current_user["_id"],
        session_id=session_id,
        recommendation_docs=new_recs,
    )

    return GenerationAcceptedResponse(
        session_id=session_id,
        status=JobState.GENERATING,
        job_ids=job_ids,
        message=f"Queued {len(job_ids)} additional hairstyle try-on(s).",
    )


# ---- Results Endpoints ----

@results_router.get("/{session_id}")
def get_session_results(
    session_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Return full session analysis, recommendations, and generated virtual try-on images."""
    session = _get_owned_session(session_id, current_user["_id"])
    storage = StorageService()

    orig_id = session["original_image_asset_id"]
    orig_asset = db_manager.collection("image_assets").find_one({"_id": orig_id}) or {}
    orig_url = storage.build_authorized_image_url(
        image_id=orig_id,
        user_id=current_user["_id"],
        storage_backend=orig_asset.get("storage_backend", "local_private"),
        cloudinary_public_id=orig_asset.get("cloudinary_public_id"),
    )

    recs = list(db_manager.collection("recommendations").find({"session_id": session_id}).sort("created_at", 1))
    gen_items = _build_generated_image_items(session_id, current_user["_id"])
    gen_by_rec = {g.recommendation_id: g.model_dump() for g in gen_items}

    cards = []
    for r in recs:
        cards.append(
            {
                "recommendation_id": r["_id"],
                "hairstyle_id": r.get("hairstyle_id"),
                "hairstyle_name": r["hairstyle_name"],
                "category": r.get("category"),
                "suitability_reason": r["suitability_reason"],
                "hair_length": r["hair_length"],
                "hair_texture": r["hair_texture"],
                "fade_type": r.get("fade_type"),
                "maintenance_level": r["maintenance_level"],
                "styling_instructions": r["styling_instructions"],
                "barber_instructions": r["barber_instructions"],
                "required_hair_growth": r.get("required_hair_growth"),
                "generation_prompt": r["generation_prompt"],
                "generated_image": gen_by_rec.get(r["_id"]),
            }
        )

    completed_count = sum(1 for g in gen_items if g.generation_status == JobState.COMPLETED and g.image_url)

    return {
        "session_id": session_id,
        "ai_mode": settings.AI_MODE,
        "original_image_id": orig_id,
        "original_image_url": orig_url,
        "face_shape": session.get("face_shape"),
        "face_shape_details": session.get("face_shape_details") or {},
        "facial_measurements": session.get("facial_measurements") or {},
        "overlay_landmarks": session.get("overlay_landmarks") or {},
        "hair_analysis": session.get("hair_analysis") or {},
        "user_preferences": session.get("user_preferences") or {},
        "analysis_status": session.get("analysis_status"),
        "generation_status": session.get("generation_status"),
        "current_stage": session.get("current_stage"),
        "completed_count": completed_count,
        "results": cards,
        "created_at": session["created_at"],
        "updated_at": session["updated_at"],
    }


@results_router.get("/images/{image_id}/download")
def download_generated_image(
    image_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Download a generated try-on image (by generated_image id or image_asset_id) with ownership verification."""
    gen_doc = db_manager.collection("generated_images").find_one(
        {"$or": [{"_id": image_id}, {"image_asset_id": image_id}]}
    )
    if not gen_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Generated image not found.")

    session = _get_owned_session(gen_doc["session_id"], current_user["_id"])
    asset_id = gen_doc.get("image_asset_id")
    if not asset_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image file not available.")

    asset = db_manager.collection("image_assets").find_one({"_id": asset_id})
    if not asset or asset["user_id"] != session["user_id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized.")

    storage = StorageService()
    data, mime = storage.load_image_bytes(
        asset_id=asset["_id"],
        storage_backend=asset.get("storage_backend", "local_private"),
        local_path=asset.get("local_path"),
        cloudinary_public_id=asset.get("cloudinary_public_id"),
    )
    ext = "png" if "png" in mime else "jpg"
    slug = "".join(c if c.isalnum() else "-" for c in gen_doc.get("hairstyle_name", "style").lower()).strip("-")
    filename = f"stylemorph-{slug or 'tryon'}.{ext}"

    return Response(
        content=data,
        media_type=mime,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@results_router.delete("/images/{image_id}")
def delete_generated_image(
    image_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Delete an individual generated virtual try-on photograph owned by the user."""
    gen_col = db_manager.collection("generated_images")
    gen_doc = gen_col.find_one({"$or": [{"_id": image_id}, {"image_asset_id": image_id}]})
    if not gen_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Generated image not found.")

    _get_owned_session(gen_doc["session_id"], current_user["_id"])

    asset_id = gen_doc.get("image_asset_id")
    if asset_id:
        asset = db_manager.collection("image_assets").find_one({"_id": asset_id})
        if asset:
            StorageService().delete_image(
                asset_id=asset["_id"],
                storage_backend=asset.get("storage_backend", "local_private"),
                local_path=asset.get("local_path"),
                cloudinary_public_id=asset.get("cloudinary_public_id"),
            )
            db_manager.collection("image_assets").delete_one({"_id": asset_id})

    gen_col.delete_one({"_id": gen_doc["_id"]})
    db_manager.collection("saved_hairstyles").delete_many({"generated_image_id": gen_doc["_id"]})
    return {"message": "Generated image deleted.", "id": gen_doc["_id"]}
