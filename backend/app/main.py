"""StyleMorph AI — FastAPI Application Entrypoint."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database.mongo_store import db_manager
from app.middleware import RateLimitMiddleware, SecurityHeadersMiddleware
from app.routers import (
    analysis_router,
    auth_router,
    favorites_router,
    generation_router,
    hairstyles_router,
    history_router,
    recommendations_router,
    results_router,
    upload_router,
)

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("stylemorph")


@asynccontextmanager
async def lifespan(app: FastAPI):
    db_manager.connect()
    logger.info(
        "%s started | env=%s | ai_mode=%s | db=%s | storage=%s",
        settings.APP_NAME,
        settings.APP_ENV,
        settings.AI_MODE,
        db_manager.backend_type,
        "cloudinary" if settings.cloudinary_enabled else "local_private",
    )
    yield
    db_manager.disconnect()


app = FastAPI(
    title=settings.APP_NAME,
    description="AI-Powered Haircut Recommendation & Virtual Try-On System — Discover the haircut that suits you.",
    version="2.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Register all REST API routers under /api
app.include_router(auth_router, prefix="/api")
app.include_router(upload_router, prefix="/api")
app.include_router(analysis_router, prefix="/api")
app.include_router(recommendations_router, prefix="/api")
app.include_router(generation_router, prefix="/api")
app.include_router(results_router, prefix="/api")
app.include_router(hairstyles_router, prefix="/api")
app.include_router(history_router, prefix="/api")
app.include_router(favorites_router, prefix="/api")


@app.get("/")
def root():
    return {
        "name": settings.APP_NAME,
        "tagline": "Discover the haircut that suits you.",
        "version": "2.0.0",
        "docs": "/api/docs",
    }


@app.get("/api/health", tags=["System"])
def health_check():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "env": settings.APP_ENV,
        "ai_mode": settings.AI_MODE,
        "text_model": settings.GEMINI_TEXT_MODEL,
        "image_model": settings.GEMINI_IMAGE_MODEL,
    }


@app.get("/api/ready", tags=["System"])
def readiness_check():
    db_ok = db_manager.is_ready()
    return {
        "ready": db_ok,
        "database": db_manager.backend_type,
        "storage": "cloudinary" if settings.cloudinary_enabled else "local_private",
        "ai_mode": settings.AI_MODE,
    }
