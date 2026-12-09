"""Pydantic v2 request and response schemas for StyleMorph AI REST API."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, EmailStr, Field


class JobState(str, Enum):
    PENDING = "PENDING"
    ANALYZING = "ANALYZING"
    RECOMMENDING = "RECOMMENDING"
    GENERATING = "GENERATING"
    VALIDATING = "VALIDATING"
    PARTIALLY_COMPLETED = "PARTIALLY_COMPLETED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


# ---- Auth ----

class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10)


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = None


class UserPreferencesSchema(BaseModel):
    hairstyle_category: str = "All styles"
    preferred_length: str = "AI decides"
    preferred_style: str = "AI decides"
    maintenance_level: str = "Any"
    hair_texture: str = "Keep natural texture"
    hair_colour: str = "Keep original colour"
    custom_colour: Optional[str] = None
    keep_facial_hair: bool = True
    avoid_extreme: bool = False
    prefer_low_maintenance: bool = False
    keep_hairline: bool = True
    only_immediately_achievable: bool = False
    allow_hair_growth: bool = True
    consent_for_identity_check: bool = False


class UpdateProfileRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    preferences: Optional[UserPreferencesSchema] = None


class UserResponse(BaseModel):
    id: str
    name: str
    email: EmailStr
    profile_image: Optional[str] = None
    preferences: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class AuthTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserResponse


# ---- Upload & Analysis ----

class UploadResponse(BaseModel):
    session_id: str
    image_id: str
    image_url: str
    width: int
    height: int
    face_detected: bool
    quality_warnings: List[str] = Field(default_factory=list)
    analysis_status: str
    generation_status: str


class AnalysisPatchRequest(BaseModel):
    face_shape: Optional[Literal["Oval", "Round", "Square", "Heart", "Diamond", "Oblong"]] = None
    hair_analysis: Optional[Dict[str, Any]] = None
    user_preferences: Optional[UserPreferencesSchema] = None


class AnalysisResponse(BaseModel):
    session_id: str
    original_image_id: str
    original_image_url: str
    face_shape: Optional[str] = None
    face_shape_details: Dict[str, Any] = Field(default_factory=dict)
    facial_measurements: Dict[str, Any] = Field(default_factory=dict)
    head_orientation: Optional[Dict[str, Any]] = None
    overlay_landmarks: Dict[str, Any] = Field(default_factory=dict)
    hair_analysis: Dict[str, Any] = Field(default_factory=dict)
    user_preferences: Dict[str, Any] = Field(default_factory=dict)
    analysis_status: str
    generation_status: str
    warnings: List[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


# ---- Recommendations ----

class RecommendationRequest(BaseModel):
    count: int = Field(default=3, ge=2, le=5)
    user_preferences: Optional[UserPreferencesSchema] = None
    exclude_hairstyle_ids: List[str] = Field(default_factory=list)


class RecommendationItem(BaseModel):
    id: str
    session_id: str
    hairstyle_id: str
    hairstyle_name: str
    category: Optional[str] = None
    suitability_reason: str
    hair_length: str
    hair_texture: str
    fade_type: Optional[str] = None
    maintenance_level: str
    styling_instructions: str
    barber_instructions: str
    required_hair_growth: Optional[str] = None
    generation_prompt: str
    reference_image_url: Optional[str] = None
    created_at: datetime


class RecommendationsResponse(BaseModel):
    session_id: str
    source: str
    recommendations: List[RecommendationItem]


# ---- Generation & Jobs ----

class StartGenerationRequest(BaseModel):
    recommendation_ids: Optional[List[str]] = None
    hairstyle_ids: Optional[List[str]] = None


class RetryGenerationRequest(BaseModel):
    recommendation_ids: Optional[List[str]] = None


class GenerateMoreRequest(BaseModel):
    count: int = Field(default=2, ge=1, le=4)
    hairstyle_id: Optional[str] = None
    user_preferences: Optional[UserPreferencesSchema] = None


class GenerationAcceptedResponse(BaseModel):
    session_id: str
    status: JobState
    job_ids: List[str]
    message: str


class JobStatusItem(BaseModel):
    job_id: str
    recommendation_id: str
    hairstyle_name: Optional[str] = None
    status: JobState
    retry_count: int = 0
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class GeneratedImageItem(BaseModel):
    id: str
    session_id: str
    recommendation_id: str
    hairstyle_id: Optional[str] = None
    hairstyle_name: str
    image_asset_id: Optional[str] = None
    image_url: Optional[str] = None
    provider: str
    model_name: str
    generation_status: JobState
    generation_duration: Optional[float] = None
    quality_validation: Dict[str, Any] = Field(default_factory=dict)
    is_mock: bool = False
    is_saved: bool = False
    favorite_id: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime


class GenerationStatusResponse(BaseModel):
    session_id: str
    generation_status: JobState
    current_stage: str
    total_jobs: int
    completed_count: int
    failed_count: int
    pending_count: int
    min_required_images: int
    ai_mode: str
    jobs: List[JobStatusItem]
    generated_images: List[GeneratedImageItem]


# ---- Favorites ----

class CreateFavoriteRequest(BaseModel):
    generated_image_id: str = Field(..., min_length=1)


class FavoriteItem(BaseModel):
    id: str
    user_id: str
    generated_image_id: str
    session_id: Optional[str] = None
    hairstyle_name: Optional[str] = None
    image_url: Optional[str] = None
    original_image_url: Optional[str] = None
    is_mock: bool = False
    created_at: datetime
