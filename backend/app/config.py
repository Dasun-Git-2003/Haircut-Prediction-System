"""Application configuration and environment validation for StyleMorph AI."""
from __future__ import annotations

import logging
from functools import lru_cache
from typing import List, Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Centralized application settings loaded from environment variables."""

    # Application
    APP_NAME: str = "StyleMorph AI"
    APP_ENV: Literal["development", "staging", "production", "test"] = "development"
    PORT: int = 8000
    LOG_LEVEL: str = "INFO"

    # Gemini AI Configuration (configurable, no hardcoded deprecated models)
    GEMINI_API_KEY: str = ""
    GOOGLE_API_KEY: str = ""  # Legacy alias supported if GEMINI_API_KEY is unset
    GEMINI_TEXT_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_IMAGE_MODEL: str = "gemini-3.1-flash-image"

    # AI Mode & Generation Controls
    AI_MODE: Literal["mock", "gemini"] = "mock"
    IMAGE_GENERATION_PROVIDER: Literal["gemini", "mock"] = "gemini"
    MIN_GENERATED_IMAGES: int = Field(default=2, ge=2, le=6)
    MAX_GENERATION_CONCURRENCY: int = Field(default=2, ge=1, le=5)
    MAX_GENERATION_RETRIES: int = Field(default=2, ge=0, le=5)
    GENERATION_TIMEOUT_SECONDS: float = Field(default=90.0, ge=10.0, le=300.0)
    RECOMMENDATION_MAX_RETRIES: int = Field(default=2, ge=0, le=5)

    # Database (MongoDB Atlas / local MongoDB; falls back to in-memory/file store in test/dev if empty)
    MONGODB_URI: str = ""
    MONGODB_DATABASE: str = "stylemorph_ai"

    # Authentication & Security
    JWT_SECRET: str = "change-this-in-production-min-32-chars-dev-key"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    RATE_LIMIT_DEFAULT: str = "120/minute"
    RATE_LIMIT_GENERATION: str = "15/minute"
    RATE_LIMIT_AUTH: str = "20/minute"

    # Storage (Cloudinary private storage or local private storage with signed URLs)
    CLOUDINARY_CLOUD_NAME: str = ""
    CLOUDINARY_API_KEY: str = ""
    CLOUDINARY_API_SECRET: str = ""
    LOCAL_STORAGE_DIR: str = "./storage"
    SIGNED_URL_TTL_SECONDS: int = 3600

    # Queue / Workers
    REDIS_URL: str = ""

    # CORS & Frontend
    FRONTEND_URL: str = "http://localhost:5173"
    CORS_ORIGINS: str = ""

    # Image Upload & CV Controls
    MAX_UPLOAD_SIZE_MB: int = Field(default=10, ge=1, le=25)
    MAX_IMAGE_PIXELS: int = 25_000_000  # 25 MP decompression bomb protection
    AI_IMAGE_MAX_DIM: int = 1024
    CV_IMAGE_MAX_DIM: int = 1280
    MIN_IMAGE_DIM: int = 200
    FACE_LANDMARKER_MODEL_PATH: str = "./ml/saved_models/face_landmarker.task"
    CUSTOM_FACE_CLASSIFIER_PATH: str = "./ml/saved_models/face_shape_classifier.joblib"

    # Optional Advanced AI Modules
    ENABLE_HAIR_SEGMENTATION: bool = False
    ENABLE_IDENTITY_VALIDATION: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def resolve_and_validate(self) -> "Settings":
        # Allow GOOGLE_API_KEY as fallback alias for GEMINI_API_KEY
        if not self.GEMINI_API_KEY and self.GOOGLE_API_KEY:
            self.GEMINI_API_KEY = self.GOOGLE_API_KEY

        if self.APP_ENV == "production":
            if len(self.JWT_SECRET) < 32 or "change-this" in self.JWT_SECRET:
                raise ValueError("JWT_SECRET must be a strong secret (>=32 chars) in production.")
            if self.AI_MODE == "gemini" and not self.GEMINI_API_KEY:
                raise ValueError("GEMINI_API_KEY is required when AI_MODE=gemini in production.")
            if not self.MONGODB_URI:
                raise ValueError("MONGODB_URI is required in production.")

        if self.AI_MODE == "gemini" and not self.GEMINI_API_KEY:
            logger.warning(
                "AI_MODE is set to 'gemini' but GEMINI_API_KEY is empty. "
                "Real Gemini API calls will fail until GEMINI_API_KEY is configured."
            )

        return self

    @property
    def max_upload_size_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def cors_origins_list(self) -> List[str]:
        origins = [self.FRONTEND_URL] if self.FRONTEND_URL else []
        if self.CORS_ORIGINS:
            origins.extend(o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip())
        # Deduplicate preserving order
        seen = set()
        result: List[str] = []
        for origin in origins:
            if origin not in seen:
                seen.add(origin)
                result.append(origin)
        return result

    @property
    def cloudinary_enabled(self) -> bool:
        return bool(
            self.CLOUDINARY_CLOUD_NAME
            and self.CLOUDINARY_API_KEY
            and self.CLOUDINARY_API_SECRET
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
