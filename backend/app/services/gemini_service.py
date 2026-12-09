"""Google GenAI (Gemini) service for multimodal hair analysis, recommendations, and virtual try-on image editing."""
from __future__ import annotations

import asyncio
import io
import json
import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image
from pydantic import BaseModel, Field, ValidationError

from app.config import Settings, settings
from app.prompts import (
    HAIR_ANALYSIS_SYSTEM_PROMPT,
    RECOMMENDATION_SYSTEM_PROMPT,
    build_recommendation_user_prompt,
    build_tryon_edit_prompt,
)

logger = logging.getLogger(__name__)


class GeminiServiceError(Exception):
    """Base error for Gemini service failures."""


class GeminiUnavailableError(GeminiServiceError):
    """Raised when Gemini API key, SDK, or configured model is unavailable."""


class GeminiImageGenerationError(GeminiServiceError):
    """Raised when Gemini fails to return a valid edited image."""


class GeminiRateLimitError(GeminiServiceError):
    """Raised when Gemini returns a rate limit / quota error."""


# ---- Structured Output Schemas ----

class HairAnalysisOutput(BaseModel):
    hair_type: str = "Unknown"
    hair_length: str = "Unknown"
    hair_colour: str = "Unknown"
    hair_volume: str = "Unknown"
    current_style: str = "Unknown"
    visible_hairline: str = "Unclear"
    existing_fringe: bool = False
    side_length_estimate: str = "Unknown"
    top_length_estimate: str = "Unknown"
    analysis_uncertain: bool = False
    notes: Optional[str] = None


class SingleRecommendationOutput(BaseModel):
    hairstyle_id: str = Field(..., min_length=1)
    hairstyle_name: str = Field(..., min_length=1)
    suitability_reason: str = Field(..., min_length=10)
    hair_length: str = Field(..., min_length=1)
    hair_texture: str = Field(..., min_length=1)
    fade_type: Optional[str] = None
    maintenance_level: str = Field(..., min_length=1)
    styling_instructions: str = Field(..., min_length=5)
    barber_instructions: str = Field(..., min_length=5)
    required_hair_growth: Optional[str] = None
    generation_prompt: str = Field(..., min_length=10)


class RecommendationsBatchOutput(BaseModel):
    recommendations: List[SingleRecommendationOutput] = Field(..., min_length=2)


@dataclass
class ImageEditResult:
    image_bytes: bytes
    mime_type: str
    model_name: str
    duration_seconds: float
    provider_request_id: Optional[str] = None
    usage_metadata: Dict[str, Any] = field(default_factory=dict)
    text_response: Optional[str] = None


def extract_json_payload(raw_text: str) -> str:
    """Strip markdown code fences and isolate JSON object from model output."""
    text = (raw_text or "").strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if fence_match:
        return fence_match.group(1)
    first_brace = text.find("{")
    last_brace = text.rfind("}")
    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        return text[first_brace : last_brace + 1]
    return text


def extract_image_from_gemini_response(response: Any) -> Tuple[bytes, str, Optional[str]]:
    """
    Extract actual image bytes from a google-genai GenerateContentResponse.
    Never treats a text-only response as a valid image generation.
    """
    text_parts: List[str] = []
    candidates = getattr(response, "candidates", None) or []

    for candidate in candidates:
        content = getattr(candidate, "content", None)
        parts = getattr(content, "parts", None) or []
        for part in parts:
            inline_data = getattr(part, "inline_data", None)
            if inline_data and getattr(inline_data, "data", None):
                raw_bytes = inline_data.data
                if isinstance(raw_bytes, str):
                    import base64
                    raw_bytes = base64.b64decode(raw_bytes)
                mime_type = getattr(inline_data, "mime_type", None) or "image/png"
                # Verify bytes decode as a real image
                try:
                    with Image.open(io.BytesIO(raw_bytes)) as img:
                        img.verify()
                    with Image.open(io.BytesIO(raw_bytes)) as img:
                        width, height = img.size
                        if width < 64 or height < 64:
                            raise GeminiImageGenerationError(
                                f"Generated image dimensions too small ({width}x{height})."
                            )
                except GeminiImageGenerationError:
                    raise
                except Exception as exc:
                    raise GeminiImageGenerationError(
                        f"Model returned inline data that is not a valid image: {exc}"
                    ) from exc

                return raw_bytes, mime_type, (" ".join(text_parts).strip() or None)

            text = getattr(part, "text", None)
            if text:
                text_parts.append(text)

    combined_text = " ".join(text_parts).strip()
    raise GeminiImageGenerationError(
        "Gemini returned no image data (text-only or empty response)."
        + (f" Model message: {combined_text[:240]}" if combined_text else "")
    )


def _is_retryable_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    retry_signals = [
        "429",
        "resource_exhausted",
        "rate limit",
        "quota",
        "503",
        "500",
        "unavailable",
        "deadline",
        "timeout",
        "temporarily",
        "connection",
    ]
    return any(sig in msg for sig in retry_signals)


def _is_rate_limit_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(sig in msg for sig in ["429", "resource_exhausted", "rate limit", "quota"])


class GeminiService:
    """Wrapper around Google GenAI SDK with configurable models, validation, and retries."""

    def __init__(self, app_settings: Optional[Settings] = None):
        self.settings = app_settings or settings
        self._client = None

    def _get_client(self):
        if self._client is not None:
            return self._client

        api_key = (self.settings.GEMINI_API_KEY or "").strip()
        if not api_key:
            raise GeminiUnavailableError(
                "GEMINI_API_KEY is not configured. Set GEMINI_API_KEY in backend/.env or switch AI_MODE=mock."
            )

        try:
            from google import genai
            self._client = genai.Client(api_key=api_key)
            return self._client
        except Exception as exc:
            raise GeminiUnavailableError(f"Failed to initialize Google GenAI SDK client: {exc}") from exc

    def verify_models(self) -> Dict[str, Any]:
        """Verify that configured GEMINI_TEXT_MODEL and GEMINI_IMAGE_MODEL exist on the account."""
        client = self._get_client()
        available = {m.name.replace("models/", "") for m in client.models.list()}
        text_model = self.settings.GEMINI_TEXT_MODEL.replace("models/", "")
        image_model = self.settings.GEMINI_IMAGE_MODEL.replace("models/", "")
        return {
            "text_model": text_model,
            "text_model_available": text_model in available,
            "image_model": image_model,
            "image_model_available": image_model in available,
            "available_image_models": sorted(m for m in available if "image" in m.lower()),
        }

    async def analyze_hair_characteristics(
        self,
        image_bytes: bytes,
        mime_type: str = "image/jpeg",
    ) -> HairAnalysisOutput:
        """Analyze visible hair characteristics from the original portrait via Gemini multimodal."""
        client = self._get_client()
        from google.genai import types

        text_model = self.settings.GEMINI_TEXT_MODEL
        if not text_model:
            raise GeminiUnavailableError("GEMINI_TEXT_MODEL is not configured.")

        image_part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
        prompt = "Analyze the visible hair characteristics in this portrait photograph and return strict JSON."

        last_error: Optional[Exception] = None
        for attempt in range(self.settings.RECOMMENDATION_MAX_RETRIES + 1):
            try:
                response = await asyncio.wait_for(
                    asyncio.to_thread(
                        client.models.generate_content,
                        model=text_model,
                        contents=[image_part, prompt],
                        config=types.GenerateContentConfig(
                            system_instruction=HAIR_ANALYSIS_SYSTEM_PROMPT,
                            response_mime_type="application/json",
                            temperature=0.2,
                        ),
                    ),
                    timeout=self.settings.GENERATION_TIMEOUT_SECONDS,
                )
                raw_json = extract_json_payload(getattr(response, "text", "") or "")
                parsed = json.loads(raw_json)
                return HairAnalysisOutput.model_validate(parsed)
            except (ValidationError, json.JSONDecodeError) as exc:
                last_error = exc
                logger.warning("Hair analysis JSON validation failed (attempt %d): %s", attempt + 1, exc)
            except Exception as exc:
                last_error = exc
                if attempt < self.settings.RECOMMENDATION_MAX_RETRIES and _is_retryable_error(exc):
                    await asyncio.sleep(min(8.0, 1.5 * (2 ** attempt)))
                    continue
                break

        raise GeminiServiceError(f"Gemini hair characteristics analysis failed: {last_error}")

    async def generate_recommendations(
        self,
        image_bytes: bytes,
        mime_type: str,
        face_analysis: Dict[str, Any],
        hair_analysis: Dict[str, Any],
        user_preferences: Dict[str, Any],
        candidate_hairstyles: List[Dict[str, Any]],
        count: int = 3,
        exclude_ids: Optional[List[str]] = None,
    ) -> List[SingleRecommendationOutput]:
        """Generate structured personalized hairstyle recommendations validated against candidate IDs."""
        client = self._get_client()
        from google.genai import types

        text_model = self.settings.GEMINI_TEXT_MODEL
        if not text_model:
            raise GeminiUnavailableError("GEMINI_TEXT_MODEL is not configured.")

        valid_ids = {h["id"] for h in candidate_hairstyles}
        excluded = set(exclude_ids or [])
        allowed_ids = valid_ids - excluded
        if len(allowed_ids) < 2:
            allowed_ids = valid_ids

        user_prompt = build_recommendation_user_prompt(
            face_analysis=face_analysis,
            hair_analysis=hair_analysis,
            user_preferences=user_preferences,
            candidate_hairstyles=[h for h in candidate_hairstyles if h["id"] in allowed_ids],
            count=count,
            exclude_ids=list(excluded),
        )
        image_part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)

        last_error: Optional[Exception] = None
        for attempt in range(self.settings.RECOMMENDATION_MAX_RETRIES + 1):
            try:
                response = await asyncio.wait_for(
                    asyncio.to_thread(
                        client.models.generate_content,
                        model=text_model,
                        contents=[image_part, user_prompt],
                        config=types.GenerateContentConfig(
                            system_instruction=RECOMMENDATION_SYSTEM_PROMPT,
                            response_mime_type="application/json",
                            temperature=0.4,
                        ),
                    ),
                    timeout=self.settings.GENERATION_TIMEOUT_SECONDS,
                )
                raw_json = extract_json_payload(getattr(response, "text", "") or "")
                parsed = json.loads(raw_json)
                batch = RecommendationsBatchOutput.model_validate(parsed)

                # Reject unknown hairstyle IDs and duplicate recommendations
                validated: List[SingleRecommendationOutput] = []
                seen_ids = set()
                seen_names = set()
                for item in batch.recommendations:
                    if item.hairstyle_id not in allowed_ids:
                        raise ValueError(f"Unknown or disallowed hairstyle_id returned: {item.hairstyle_id}")
                    if item.hairstyle_id in seen_ids or item.hairstyle_name.lower() in seen_names:
                        raise ValueError(f"Duplicate hairstyle returned: {item.hairstyle_id} / {item.hairstyle_name}")
                    seen_ids.add(item.hairstyle_id)
                    seen_names.add(item.hairstyle_name.lower())
                    validated.append(item)

                if len(validated) < 2:
                    raise ValueError("Fewer than 2 valid distinct recommendations returned.")

                return validated[: max(2, count)]
            except (ValidationError, json.JSONDecodeError, ValueError) as exc:
                last_error = exc
                logger.warning("Gemini recommendation validation failed (attempt %d): %s", attempt + 1, exc)
            except Exception as exc:
                last_error = exc
                if attempt < self.settings.RECOMMENDATION_MAX_RETRIES and _is_retryable_error(exc):
                    await asyncio.sleep(min(8.0, 1.5 * (2 ** attempt)))
                    continue
                break

        raise GeminiServiceError(f"Gemini recommendation generation failed: {last_error}")

    async def edit_hairstyle_image(
        self,
        original_image_bytes: bytes,
        original_mime_type: str,
        hairstyle_name: str,
        hair_length: str = "",
        hair_texture: str = "",
        hair_colour: str = "Keep original hair colour",
        fade_type: str = "",
        generation_prompt: str = "",
        keep_facial_hair: bool = True,
        keep_hairline: bool = True,
        reference_image_bytes: Optional[bytes] = None,
        reference_mime_type: Optional[str] = None,
    ) -> ImageEditResult:
        """
        Apply a hairstyle directly to the ORIGINAL uploaded photograph using Gemini image editing.
        Always sends original_image_bytes as the identity reference.
        """
        client = self._get_client()
        from google.genai import types

        image_model = self.settings.GEMINI_IMAGE_MODEL
        if not image_model:
            raise GeminiUnavailableError("GEMINI_IMAGE_MODEL is not configured.")

        edit_prompt = build_tryon_edit_prompt(
            hairstyle_name=hairstyle_name,
            hair_length=hair_length,
            hair_texture=hair_texture,
            hair_colour=hair_colour,
            fade_type=fade_type,
            generation_prompt=generation_prompt,
            keep_facial_hair=keep_facial_hair,
            keep_hairline=keep_hairline,
            has_reference_image=bool(reference_image_bytes),
        )

        contents: List[Any] = [
            types.Part.from_bytes(data=original_image_bytes, mime_type=original_mime_type or "image/jpeg")
        ]
        if reference_image_bytes:
            contents.append(
                types.Part.from_bytes(
                    data=reference_image_bytes,
                    mime_type=reference_mime_type or "image/jpeg",
                )
            )
        contents.append(edit_prompt)

        max_retries = self.settings.MAX_GENERATION_RETRIES
        last_error: Optional[Exception] = None

        for attempt in range(max_retries + 1):
            start_ts = time.perf_counter()
            try:
                response = await asyncio.wait_for(
                    asyncio.to_thread(
                        client.models.generate_content,
                        model=image_model,
                        contents=contents,
                        config=types.GenerateContentConfig(
                            response_modalities=["IMAGE", "TEXT"],
                        ),
                    ),
                    timeout=self.settings.GENERATION_TIMEOUT_SECONDS,
                )
                duration = round(time.perf_counter() - start_ts, 3)
                img_bytes, out_mime, text_msg = extract_image_from_gemini_response(response)

                usage: Dict[str, Any] = {}
                um = getattr(response, "usage_metadata", None)
                if um is not None:
                    usage = {
                        "prompt_token_count": getattr(um, "prompt_token_count", None),
                        "candidates_token_count": getattr(um, "candidates_token_count", None),
                        "total_token_count": getattr(um, "total_token_count", None),
                    }

                return ImageEditResult(
                    image_bytes=img_bytes,
                    mime_type=out_mime,
                    model_name=image_model,
                    duration_seconds=duration,
                    provider_request_id=getattr(response, "response_id", None),
                    usage_metadata=usage,
                    text_response=text_msg,
                )

            except asyncio.TimeoutError as exc:
                last_error = GeminiImageGenerationError(
                    f"Gemini image generation timed out after {self.settings.GENERATION_TIMEOUT_SECONDS}s."
                )
                logger.warning("Image generation timeout for '%s' (attempt %d)", hairstyle_name, attempt + 1)
                if attempt < max_retries:
                    await asyncio.sleep(min(10.0, 2.0 * (2 ** attempt)))
                    continue
                raise last_error from exc
            except GeminiImageGenerationError as exc:
                last_error = exc
                logger.warning(
                    "Invalid/text-only image response for '%s' (attempt %d): %s",
                    hairstyle_name,
                    attempt + 1,
                    exc,
                )
                if attempt < max_retries:
                    await asyncio.sleep(min(6.0, 1.5 * (2 ** attempt)))
                    continue
                raise
            except Exception as exc:
                last_error = exc
                if _is_rate_limit_error(exc):
                    logger.warning("Gemini rate limit hit for '%s' (attempt %d): %s", hairstyle_name, attempt + 1, exc)
                    if attempt < max_retries:
                        await asyncio.sleep(min(20.0, 3.0 * (2 ** attempt)))
                        continue
                    raise GeminiRateLimitError(f"Gemini API rate limit exceeded: {exc}") from exc

                if attempt < max_retries and _is_retryable_error(exc):
                    logger.warning("Transient Gemini error for '%s' (attempt %d): %s", hairstyle_name, attempt + 1, exc)
                    await asyncio.sleep(min(12.0, 2.0 * (2 ** attempt)))
                    continue
                raise GeminiImageGenerationError(f"Gemini image editing failed: {exc}") from exc

        raise GeminiImageGenerationError(f"Image generation exhausted retries: {last_error}")
