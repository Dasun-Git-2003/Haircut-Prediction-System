from pydantic import BaseModel, ConfigDict, field_validator
from typing import List, Optional, Union, Any
from app.schemas.hairstyle import HairstyleResponse

class UserPreferences(BaseModel):
    preferred_length: Optional[Any] = None
    maintenance: Optional[Any] = None
    style: Optional[Any] = None
    lifestyle: Optional[Any] = None
    haircut_category: Optional[Any] = None

    @field_validator("preferred_length", "maintenance", "style", "lifestyle", "haircut_category", mode="before")
    @classmethod
    def extract_single_preference(cls, v):
        if isinstance(v, list):
            # Take the first non-'no_preference' entry, or None
            valid = [item for item in v if item and item != "no_preference"]
            return valid[0] if valid else None
        if v == "no_preference":
            return None
        return v

class RecommendationResult(BaseModel):
    id: str
    score: float
    reasons: List[str]
    explanation: str
    rank: int
    hairstyle: HairstyleResponse
    
    model_config = ConfigDict(from_attributes=True)

class RecommendationResponse(BaseModel):
    session_id: str
    recommendations: List[RecommendationResult]
    
    model_config = ConfigDict(from_attributes=True)
