"""Virtual try-on image generation service with provider interface and parallel execution."""
from __future__ import annotations

import abc
import asyncio
import io
import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from PIL import Image, ImageDraw, ImageEnhance, ImageOps

from app.config import Settings, settings
from app.services.gemini_service import (
    GeminiImageGenerationError,
    GeminiService,
    GeminiUnavailableError,
)

logger = logging.getLogger(__name__)


@dataclass
class TryOnGenerationRequest:
    """Single independent hairstyle virtual try-on request."""

    original_image_bytes: bytes
    original_mime_type: str
    hairstyle_name: str
    hairstyle_id: Optional[str] = None
    recommendation_id: Optional[str] = None
    hair_length: str = ""
    hair_texture: str = ""
    hair_colour: str = "Keep original hair colour"
    fade_type: str = ""
    generation_prompt: str = ""
    user_preferences: Dict[str, Any] = field(default_factory=dict)
    reference_image_bytes: Optional[bytes] = None
    reference_mime_type: Optional[str] = None
    hair_mask_bytes: Optional[bytes] = None  # Used only by providers supporting explicit masks


@dataclass
class TryOnGenerationOutput:
    """Outcome of a single virtual try-on generation request."""

    success: bool
    hairstyle_name: str
    hairstyle_id: Optional[str] = None
    recommendation_id: Optional[str] = None
    image_bytes: Optional[bytes] = None
    mime_type: str = "image/png"
    provider: str = "gemini"
    model_name: str = ""
    duration_seconds: float = 0.0
    provider_request_id: Optional[str] = None
    usage_metadata: Dict[str, Any] = field(default_factory=dict)
    is_mock: bool = False
    error_message: Optional[str] = None


class ImageGenerationProvider(abc.ABC):
    """Abstract provider interface for virtual hairstyle image editing."""

    provider_name: str = "base"
    supports_explicit_mask: bool = False

    @abc.abstractmethod
    async def generate_tryon(self, request: TryOnGenerationRequest) -> TryOnGenerationOutput:
        """Apply target hairstyle to request.original_image_bytes."""


class GeminiImageProvider(ImageGenerationProvider):
    """Production Gemini reference-image editing provider (never substitutes generic images)."""

    provider_name = "gemini"
    supports_explicit_mask = False

    def __init__(self, gemini_service: Optional[GeminiService] = None, app_settings: Optional[Settings] = None):
        self.settings = app_settings or settings
        self.gemini = gemini_service or GeminiService(self.settings)

    async def generate_tryon(self, request: TryOnGenerationRequest) -> TryOnGenerationOutput:
        prefs = request.user_preferences or {}
        keep_facial_hair = prefs.get("keep_facial_hair", True)
        keep_hairline = prefs.get("keep_hairline", True)
        hair_colour = request.hair_colour or prefs.get("hair_colour") or "Keep original hair colour"

        try:
            result = await self.gemini.edit_hairstyle_image(
                original_image_bytes=request.original_image_bytes,
                original_mime_type=request.original_mime_type,
                hairstyle_name=request.hairstyle_name,
                hair_length=request.hair_length,
                hair_texture=request.hair_texture,
                hair_colour=hair_colour,
                fade_type=request.fade_type,
                generation_prompt=request.generation_prompt,
                keep_facial_hair=keep_facial_hair,
                keep_hairline=keep_hairline,
                reference_image_bytes=request.reference_image_bytes,
                reference_mime_type=request.reference_mime_type,
            )
            return TryOnGenerationOutput(
                success=True,
                hairstyle_name=request.hairstyle_name,
                hairstyle_id=request.hairstyle_id,
                recommendation_id=request.recommendation_id,
                image_bytes=result.image_bytes,
                mime_type=result.mime_type,
                provider=self.provider_name,
                model_name=result.model_name,
                duration_seconds=result.duration_seconds,
                provider_request_id=result.provider_request_id,
                usage_metadata=result.usage_metadata,
                is_mock=False,
            )
        except (GeminiImageGenerationError, GeminiUnavailableError, Exception) as exc:
            logger.error("GeminiImageProvider failed for '%s': %s", request.hairstyle_name, exc)
            return TryOnGenerationOutput(
                success=False,
                hairstyle_name=request.hairstyle_name,
                hairstyle_id=request.hairstyle_id,
                recommendation_id=request.recommendation_id,
                provider=self.provider_name,
                model_name=self.settings.GEMINI_IMAGE_MODEL,
                is_mock=False,
                error_message=str(exc),
            )


class MockImageProvider(ImageGenerationProvider):
    """
    Development/testing mock provider.
    Creates a clearly labelled demonstration image derived from the original photo so developers
    can test UI/API flows without spending Gemini credits. Never used silently in AI_MODE=gemini.
    """

    provider_name = "mock"
    supports_explicit_mask = False

    async def generate_tryon(self, request: TryOnGenerationRequest) -> TryOnGenerationOutput:
        start_ts = time.perf_counter()
        await asyncio.sleep(0.15)  # Simulate brief async generation
        try:
            with Image.open(io.BytesIO(request.original_image_bytes)) as src:
                img = ImageOps.exif_transpose(src).convert("RGB")
                # Deterministic subtle visual distinction per hairstyle name in mock mode
                style_hash = sum(ord(c) for c in request.hairstyle_name)
                brightness = 0.96 + (style_hash % 9) * 0.01
                contrast = 1.02 + (style_hash % 5) * 0.015
                img = ImageEnhance.Brightness(img).enhance(brightness)
                img = ImageEnhance.Contrast(img).enhance(contrast)

                # Apply subtle top hair-region shading tint so diff validators see a distinct region
                w, h = img.size
                overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                draw = ImageDraw.Draw(overlay)
                r = 65 + (style_hash * 17) % 70
                g = 50 + (style_hash * 29) % 60
                b = 95 + (style_hash * 41) % 85
                draw.ellipse(
                    [int(w * 0.18), int(h * 0.03), int(w * 0.82), int(h * 0.30)],
                    fill=(r, g, b, 52),
                )
                # Explicit mock mode disclosure banner at bottom
                banner_h = max(34, int(h * 0.075))
                draw.rectangle([0, h - banner_h, w, h], fill=(15, 15, 22, 215))
                label = f"MOCK DEMO PREVIEW: {request.hairstyle_name} (AI_MODE=mock)"
                draw.text((14, h - banner_h + max(8, banner_h // 4)), label, fill=(235, 230, 255, 255))

                composed = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
                out_buf = io.BytesIO()
                composed.save(out_buf, format="JPEG", quality=90)
                out_bytes = out_buf.getvalue()

            duration = round(time.perf_counter() - start_ts, 3)
            return TryOnGenerationOutput(
                success=True,
                hairstyle_name=request.hairstyle_name,
                hairstyle_id=request.hairstyle_id,
                recommendation_id=request.recommendation_id,
                image_bytes=out_bytes,
                mime_type="image/jpeg",
                provider="mock",
                model_name="mock-demo-v1",
                duration_seconds=duration,
                provider_request_id=f"mock-{uuid.uuid4().hex[:12]}",
                is_mock=True,
            )
        except Exception as exc:
            return TryOnGenerationOutput(
                success=False,
                hairstyle_name=request.hairstyle_name,
                hairstyle_id=request.hairstyle_id,
                recommendation_id=request.recommendation_id,
                provider="mock",
                model_name="mock-demo-v1",
                is_mock=True,
                error_message=f"Mock image rendering failed: {exc}",
            )


class ImageGeneratorService:
    """
    Coordinates independent parallel virtual try-on generation requests.
    Strictly enforces using the ORIGINAL uploaded image bytes for every single hairstyle.
    """

    def __init__(
        self,
        provider: Optional[ImageGenerationProvider] = None,
        app_settings: Optional[Settings] = None,
    ):
        self.settings = app_settings or settings
        self.provider = provider or self._build_provider()

    def _build_provider(self) -> ImageGenerationProvider:
        if self.settings.AI_MODE == "mock" or self.settings.IMAGE_GENERATION_PROVIDER == "mock":
            return MockImageProvider()
        return GeminiImageProvider(app_settings=self.settings)

    async def generate_single(self, request: TryOnGenerationRequest) -> TryOnGenerationOutput:
        """Generate a single virtual try-on image from the original photograph."""
        return await self.provider.generate_tryon(request)

    async def generate_batch_from_original(
        self,
        original_image_bytes: bytes,
        original_mime_type: str,
        items: List[Dict[str, Any]],
        user_preferences: Optional[Dict[str, Any]] = None,
        cancel_event: Optional[asyncio.Event] = None,
    ) -> List[TryOnGenerationOutput]:
        """
        Generate multiple independent hairstyles in parallel (bounded by MAX_GENERATION_CONCURRENCY).
        CRITICAL: Every request receives the exact same original_image_bytes — never a previous generated image.
        """
        semaphore = asyncio.Semaphore(self.settings.MAX_GENERATION_CONCURRENCY)
        prefs = user_preferences or {}

        async def _run_one(item: Dict[str, Any]) -> TryOnGenerationOutput:
            if cancel_event and cancel_event.is_set():
                return TryOnGenerationOutput(
                    success=False,
                    hairstyle_name=item.get("hairstyle_name", "Unknown"),
                    hairstyle_id=item.get("hairstyle_id"),
                    recommendation_id=item.get("recommendation_id"),
                    provider=self.provider.provider_name,
                    model_name=self.settings.GEMINI_IMAGE_MODEL if self.settings.AI_MODE == "gemini" else "mock-demo-v1",
                    is_mock=(self.provider.provider_name == "mock"),
                    error_message="Generation cancelled by user.",
                )

            async with semaphore:
                if cancel_event and cancel_event.is_set():
                    return TryOnGenerationOutput(
                        success=False,
                        hairstyle_name=item.get("hairstyle_name", "Unknown"),
                        hairstyle_id=item.get("hairstyle_id"),
                        recommendation_id=item.get("recommendation_id"),
                        provider=self.provider.provider_name,
                        error_message="Generation cancelled by user.",
                    )

                req = TryOnGenerationRequest(
                    original_image_bytes=original_image_bytes,
                    original_mime_type=original_mime_type,
                    hairstyle_name=item["hairstyle_name"],
                    hairstyle_id=item.get("hairstyle_id"),
                    recommendation_id=item.get("recommendation_id"),
                    hair_length=item.get("hair_length", ""),
                    hair_texture=item.get("hair_texture", ""),
                    hair_colour=item.get("hair_colour") or prefs.get("hair_colour", "Keep original hair colour"),
                    fade_type=item.get("fade_type", ""),
                    generation_prompt=item.get("generation_prompt", ""),
                    user_preferences=prefs,
                    reference_image_bytes=item.get("reference_image_bytes"),
                    reference_mime_type=item.get("reference_mime_type"),
                    hair_mask_bytes=item.get("hair_mask_bytes"),
                )
                return await self.provider.generate_tryon(req)

        tasks = [asyncio.create_task(_run_one(item)) for item in items]
        return list(await asyncio.gather(*tasks))
