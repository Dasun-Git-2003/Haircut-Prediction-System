"""Hairstyle knowledge base browsing, filtering, and search endpoints."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, status

from app.services.recommendation_engine import RecommendationEngine

router = APIRouter(prefix="/hairstyles", tags=["Hairstyles"])


@router.get("")
def list_hairstyles(
    face_shape: Optional[str] = Query(default=None),
    hair_type: Optional[str] = Query(default=None),
    hair_length: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    style_group: Optional[str] = Query(default=None),
    maintenance: Optional[str] = Query(default=None),
    fade_type: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    engine = RecommendationEngine()
    filtered = engine.search_hairstyles(
        face_shape=face_shape,
        hair_type=hair_type,
        hair_length=hair_length,
        category=category,
        style_group=style_group,
        maintenance=maintenance,
        fade_type=fade_type,
    )
    return {
        "total": len(filtered),
        "items": filtered[offset : offset + limit],
    }


@router.get("/search")
def search_hairstyles(
    q: Optional[str] = Query(default=None),
    face_shape: Optional[str] = Query(default=None),
    hair_type: Optional[str] = Query(default=None),
    hair_length: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    style_group: Optional[str] = Query(default=None),
    maintenance: Optional[str] = Query(default=None),
    fade_type: Optional[str] = Query(default=None),
):
    engine = RecommendationEngine()
    items = engine.search_hairstyles(
        q=q,
        face_shape=face_shape,
        hair_type=hair_type,
        hair_length=hair_length,
        category=category,
        style_group=style_group,
        maintenance=maintenance,
        fade_type=fade_type,
    )
    return {"total": len(items), "items": items}


@router.get("/{hairstyle_id}")
def get_hairstyle(hairstyle_id: str):
    engine = RecommendationEngine()
    item = engine.get_hairstyle_by_id(hairstyle_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hairstyle not found.")
    return item
