"""Image validation, EXIF normalization, metadata stripping, and CV/AI preprocessing."""
from __future__ import annotations

import io
import logging
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageOps

from app.config import settings

logger = logging.getLogger(__name__)

ALLOWED_PIL_FORMATS = {"JPEG", "PNG", "WEBP"}
FORMAT_TO_MIME = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
}

# Magic byte signatures for actual content verification
def _detect_magic_format(data: bytes) -> Optional[str]:
    if len(data) < 12:
        return None
    if data[:3] == b"\xff\xd8\xff":
        return "JPEG"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "PNG"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "WEBP"
    return None


@dataclass
class ImageQualityMetrics:
    width: int
    height: int
    blur_score: float
    mean_brightness: float
    contrast_std: float
    is_blurry: bool
    poor_lighting: bool
    lighting_issue: Optional[str] = None
    warnings: List[str] = field(default_factory=list)


@dataclass
class PreprocessedImageBundle:
    """
    Holds both:
    - original_reference_bytes: EXIF-normalized, metadata-stripped reference image (unchanged pixels)
    - ai_ready_bytes: resized copy for AI processing (<= AI_IMAGE_MAX_DIM)
    - cv_bgr_image: OpenCV BGR ndarray for Computer Vision analysis
    - mime_type: normalized MIME type
    - quality: blur/lighting quality metrics
    """

    original_reference_bytes: bytes
    ai_ready_bytes: bytes
    cv_bgr_image: np.ndarray
    mime_type: str
    width: int
    height: int
    quality: ImageQualityMetrics


class ImageValidationError(ValueError):
    """Raised when an uploaded image fails security, format, or quality validation."""

    def __init__(self, message: str, code: str = "INVALID_IMAGE", guidance: Optional[str] = None):
        super().__init__(message)
        self.code = code
        self.guidance = guidance or (
            "Please upload a clear, well-lit, front-facing portrait photo (JPG, PNG, or WebP, up to 10 MB)."
        )


def _resize_keep_aspect(img: Image.Image, max_dim: int) -> Image.Image:
    w, h = img.size
    if max(w, h) <= max_dim:
        return img.copy()
    scale = max_dim / float(max(w, h))
    new_size = (max(1, int(round(w * scale))), max(1, int(round(h * scale))))
    return img.resize(new_size, Image.Resampling.LANCZOS)


def evaluate_image_quality(bgr_image: np.ndarray) -> ImageQualityMetrics:
    """Assess sharpness (Laplacian variance) and lighting (luminance & contrast)."""
    h, w = bgr_image.shape[:2]
    gray = cv2.cvtColor(bgr_image, cv2.COLOR_BGR2GRAY)

    blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    mean_brightness = float(np.mean(gray))
    contrast_std = float(np.std(gray))

    # Thresholds tuned so clean studio portraits with smooth backgrounds aren't falsely rejected
    is_blurry = blur_score < 22.0
    lighting_issue: Optional[str] = None
    poor_lighting = False
    warnings: List[str] = []

    if mean_brightness < 38.0:
        poor_lighting = True
        lighting_issue = "Image is too dark."
        warnings.append("Photo appears very dark; face in natural front lighting for best results.")
    elif mean_brightness > 235.0:
        poor_lighting = True
        lighting_issue = "Image is heavily overexposed."
        warnings.append("Photo appears overexposed; avoid harsh backlighting or direct glare.")
    elif contrast_std < 18.0:
        poor_lighting = True
        lighting_issue = "Image has very low contrast."
        warnings.append("Low contrast detected; clear facial details improve recommendation accuracy.")

    if is_blurry:
        warnings.append("Photo appears blurry; hold the camera steady and ensure your face is in focus.")

    return ImageQualityMetrics(
        width=w,
        height=h,
        blur_score=round(blur_score, 2),
        mean_brightness=round(mean_brightness, 2),
        contrast_std=round(contrast_std, 2),
        is_blurry=is_blurry,
        poor_lighting=poor_lighting,
        lighting_issue=lighting_issue,
        warnings=warnings,
    )


def validate_and_preprocess_image(
    raw_bytes: bytes,
    max_size_bytes: Optional[int] = None,
    enforce_quality_gates: bool = True,
) -> PreprocessedImageBundle:
    """
    Validate actual file contents, prevent decompression bombs, normalize EXIF orientation,
    strip unnecessary metadata, and prepare reference + CV + AI copies.
    """
    max_bytes = max_size_bytes or settings.max_upload_size_bytes
    if not raw_bytes:
        raise ImageValidationError("Uploaded file is empty.", code="EMPTY_FILE")

    if len(raw_bytes) > max_bytes:
        limit_mb = max_bytes // (1024 * 1024)
        raise ImageValidationError(
            f"Image exceeds maximum allowed size of {limit_mb} MB.",
            code="FILE_TOO_LARGE",
            guidance=f"Please compress or resize your photo to under {limit_mb} MB.",
        )

    # 1. Verify magic bytes (do not rely on filename extensions)
    magic_fmt = _detect_magic_format(raw_bytes)
    if magic_fmt not in ALLOWED_PIL_FORMATS:
        raise ImageValidationError(
            "Unsupported or unrecognized image format. Only JPG, JPEG, PNG, and WebP are accepted.",
            code="UNSUPPORTED_FORMAT",
            guidance="Export or save your photo as JPG, PNG, or WebP and upload again.",
        )

    # 2. Decompression bomb protection + structural integrity check
    Image.MAX_IMAGE_PIXELS = settings.MAX_IMAGE_PIXELS
    try:
        with Image.open(io.BytesIO(raw_bytes)) as check_img:
            detected_format = (check_img.format or "").upper()
            if detected_format not in ALLOWED_PIL_FORMATS:
                raise ImageValidationError(
                    f"Unsupported image format '{detected_format}'.",
                    code="UNSUPPORTED_FORMAT",
                )
            check_img.verify()
    except Image.DecompressionBombError as exc:
        raise ImageValidationError(
            "Image dimensions are excessively large and cannot be safely processed.",
            code="IMAGE_TOO_LARGE_PIXELS",
            guidance="Please resize your photograph to standard resolution (e.g., under 4000x4000 px).",
        ) from exc
    except ImageValidationError:
        raise
    except Exception as exc:
        raise ImageValidationError(
            "Uploaded file appears corrupted or is not a valid image.",
            code="CORRUPTED_IMAGE",
            guidance="Try re-saving the photograph or uploading a different image.",
        ) from exc

    # 3. Decode, apply EXIF orientation normalization, convert to RGB, strip metadata
    try:
        with Image.open(io.BytesIO(raw_bytes)) as src:
            normalized = ImageOps.exif_transpose(src)
            if normalized.mode not in ("RGB", "RGBA"):
                normalized = normalized.convert("RGB")
            elif normalized.mode == "RGBA":
                # Composite onto neutral dark/white? Preserve alpha cleanly onto white for JPEG reference
                bg = Image.new("RGB", normalized.size, (255, 255, 255))
                bg.paste(normalized, mask=normalized.split()[3])
                normalized = bg

            width, height = normalized.size
            if width < settings.MIN_IMAGE_DIM or height < settings.MIN_IMAGE_DIM:
                raise ImageValidationError(
                    f"Image resolution ({width}x{height}) is too low. Minimum required is "
                    f"{settings.MIN_IMAGE_DIM}x{settings.MIN_IMAGE_DIM} pixels.",
                    code="RESOLUTION_TOO_LOW",
                    guidance="Upload a higher-resolution portrait photo so facial features are clearly visible.",
                )

            # Save unchanged orientation-normalized reference image without EXIF metadata
            ref_buf = io.BytesIO()
            normalized.save(ref_buf, format="JPEG", quality=95, optimize=True)
            original_reference_bytes = ref_buf.getvalue()

            # Create AI-sized copy (<= AI_IMAGE_MAX_DIM)
            ai_img = _resize_keep_aspect(normalized, settings.AI_IMAGE_MAX_DIM)
            ai_buf = io.BytesIO()
            ai_img.save(ai_buf, format="JPEG", quality=92, optimize=True)
            ai_ready_bytes = ai_buf.getvalue()

            # Create separate CV-sized BGR copy (<= CV_IMAGE_MAX_DIM)
            cv_img_pil = _resize_keep_aspect(normalized, settings.CV_IMAGE_MAX_DIM)
            rgb_np = np.array(cv_img_pil, dtype=np.uint8)
            cv_bgr = cv2.cvtColor(rgb_np, cv2.COLOR_RGB2BGR)
    except ImageValidationError:
        raise
    except Exception as exc:
        raise ImageValidationError(
            f"Failed to decode and normalize image: {exc}",
            code="DECODE_FAILED",
        ) from exc

    quality = evaluate_image_quality(cv_bgr)

    if enforce_quality_gates:
        if quality.blur_score < 12.0:
            raise ImageValidationError(
                "Photograph is too blurry for accurate facial analysis.",
                code="IMAGE_TOO_BLURRY",
                guidance="Please upload a sharper, in-focus portrait photograph.",
            )
        if quality.mean_brightness < 25.0:
            raise ImageValidationError(
                "Photograph is too dark for accurate facial analysis.",
                code="POOR_LIGHTING_DARK",
                guidance="Please take or choose a photo with clear, even front lighting.",
            )
        if quality.mean_brightness > 246.0:
            raise ImageValidationError(
                "Photograph is heavily overexposed.",
                code="POOR_LIGHTING_BRIGHT",
                guidance="Please avoid harsh glare or overexposure and upload a balanced portrait.",
            )

    return PreprocessedImageBundle(
        original_reference_bytes=original_reference_bytes,
        ai_ready_bytes=ai_ready_bytes,
        cv_bgr_image=cv_bgr,
        mime_type="image/jpeg",
        width=width,
        height=height,
        quality=quality,
    )
