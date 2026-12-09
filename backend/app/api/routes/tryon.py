from fastapi import APIRouter, Depends, HTTPException, Body, UploadFile, File, Form
from typing import Optional
import os
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.dependencies import get_db
from app.core.config import settings
from app.schemas.tryon import TryOnRequest, TryOnResponse, DirectImageEditRequest, DirectImageEditResponse
from app.repositories.tryon_repository import TryOnRepository
from app.repositories.analysis_repository import AnalysisRepository
from app.repositories.hairstyle_repository import HairstyleRepository
from app.repositories.recommendation_repository import RecommendationRepository
from app.services.tryon_service import TryOnService

router = APIRouter()

from app.repositories.mongo_tryon_repository import MongoTryOnRepository
from app.repositories.mongo_analysis_repository import MongoAnalysisRepository
from app.repositories.mongo_hairstyle_repository import MongoHairstyleRepository
from app.repositories.mongo_recommendation_repository import MongoRecommendationRepository

def get_tryon_service(db: AsyncSession = Depends(get_db)) -> TryOnService:
    return TryOnService(
        tryon_repo=MongoTryOnRepository(TryOnRepository(db)),
        analysis_repo=MongoAnalysisRepository(AnalysisRepository(db)),
        hairstyle_repo=MongoHairstyleRepository(HairstyleRepository(db)),
        recommendation_repo=MongoRecommendationRepository(RecommendationRepository(db))
    )

@router.post("/generate", response_model=TryOnResponse)
async def generate_tryon_body(
    request: TryOnRequest,
    service: TryOnService = Depends(get_tryon_service)
):
    try:
        if not request.recommendation_id:
            raise HTTPException(status_code=400, detail="Recommendation ID required")
        return await service.generate_tryon(request.recommendation_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate try-on: {str(e)}")

@router.post("/edit", response_model=DirectImageEditResponse)
async def edit_image_upload(
    file: UploadFile = File(...),
    prompt: str = Form(...),
    hairstyle_name: str = Form("Modern Haircut"),
    service: TryOnService = Depends(get_tryon_service)
):
    """
    Direct Image Editing Pipeline:
    FastAPI -> Image Editing API -> Generated Image
    Uploads a photograph and instruction prompt, executes haircut styling, and returns the generated image.
    """
    try:
        image_bytes = await file.read()
        if not image_bytes:
            raise HTTPException(status_code=400, detail="Empty file provided")
            
        result = await service.edit_image_hairstyle(
            image_bytes=image_bytes,
            prompt=prompt,
            hairstyle_name=hairstyle_name,
            original_filename=file.filename or "uploaded.jpg"
        )
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Image editing failed: {str(e)}")

@router.post("/edit-json", response_model=DirectImageEditResponse)
async def edit_image_json(
    request: DirectImageEditRequest = Body(...),
    service: TryOnService = Depends(get_tryon_service)
):
    """
    Direct Image Editing Pipeline (JSON):
    FastAPI -> Image Editing API -> Generated Image
    Accepts existing image path/URL or session ID and an editing prompt.
    """
    try:
        image_bytes = None
        orig_filename = "reference.jpg"
        
        # 1. Try resolving from session_id
        if request.session_id:
            session = await service.analysis_repo.get_by_id(request.session_id)
            if session and session.original_image_path and os.path.exists(session.original_image_path):
                with open(session.original_image_path, "rb") as f:
                    image_bytes = f.read()
                orig_filename = os.path.basename(session.original_image_path)
                
        # 2. Try resolving from image_url
        if not image_bytes and request.image_url:
            cleaned = request.image_url.strip()
            if cleaned.startswith("/uploads/"):
                local_path = os.path.join(settings.UPLOAD_DIR, os.path.basename(cleaned))
                if os.path.exists(local_path):
                    with open(local_path, "rb") as f:
                        image_bytes = f.read()
                    orig_filename = os.path.basename(local_path)
            elif os.path.exists(cleaned):
                with open(cleaned, "rb") as f:
                    image_bytes = f.read()
                orig_filename = os.path.basename(cleaned)
                
        # Fallback to latest uploaded image if none specified
        if not image_bytes:
            upload_files = os.listdir(settings.UPLOAD_DIR) if os.path.exists(settings.UPLOAD_DIR) else []
            if upload_files:
                latest_file = os.path.join(settings.UPLOAD_DIR, sorted(upload_files)[-1])
                with open(latest_file, "rb") as f:
                    image_bytes = f.read()
                orig_filename = os.path.basename(latest_file)
            else:
                raise HTTPException(status_code=400, detail="No source image found to edit")

        result = await service.edit_image_hairstyle(
            image_bytes=image_bytes,
            prompt=request.prompt,
            hairstyle_name=request.hairstyle_name or "Modern Haircut",
            original_filename=orig_filename
        )
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Image editing failed: {str(e)}")

@router.post("/{recommendation_id}", response_model=TryOnResponse)
async def generate_tryon_param(
    recommendation_id: str,
    service: TryOnService = Depends(get_tryon_service)
):
    try:
        return await service.generate_tryon(recommendation_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate try-on: {str(e)}")

@router.get("/{id}", response_model=TryOnResponse)
async def get_tryon(
    id: str,
    service: TryOnService = Depends(get_tryon_service)
):
    try:
        return await service.get_tryon_by_id(id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve try-on: {str(e)}")


