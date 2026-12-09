"""Post-generation image quality, identity geometry, background preservation, and modification validator."""
from __future__ import annotations

import io
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
from PIL import Image

from app.config import settings
from app.services.face_detection import FaceDetectionService
from app.services.facial_landmarks import FacialLandmarkService

logger = logging.getLogger(__name__)


@dataclass
class QualityValidationReport:
    is_valid: bool
    passed_checks: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    failure_reasons: List[str] = field(default_factory=list)
    needs_review: bool = False
    recommend_regeneration: bool = False
    metrics: Dict[str, Any] = field(default_factory=dict)
    identity_disclaimer: str = (
        "Generative AI virtual try-on is an approximation and cannot guarantee perfect identity preservation."
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "is_valid": self.is_valid,
            "passed_checks": self.passed_checks,
            "warnings": self.warnings,
            "failure_reasons": self.failure_reasons,
            "needs_review": self.needs_review,
            "recommend_regeneration": self.recommend_regeneration,
            "metrics": self.metrics,
            "identity_disclaimer": self.identity_disclaimer,
        }


class QualityValidatorService:
    """
    Validates every generated virtual try-on photograph against the original uploaded photograph:
    - Valid image decoding & sufficient resolution
    - Exactly one detectable face
    - Similar facial landmark geometry
    - Reasonable background preservation
    - Visible hairstyle modification in upper head/hair region
    - Absence of severe rendering artifacts
    - Optional consent-based face embedding cosine similarity (never persisted)
    """

    def __init__(
        self,
        face_detector: Optional[FaceDetectionService] = None,
        landmark_service: Optional[FacialLandmarkService] = None,
        enable_identity_validation: Optional[bool] = None,
    ):
        self.landmark_service = landmark_service or FacialLandmarkService()
        self.face_detector = face_detector or FaceDetectionService(
            landmarker_model_path=self.landmark_service.model_path
        )
        self.enable_identity_validation = (
            settings.ENABLE_IDENTITY_VALIDATION
            if enable_identity_validation is None
            else enable_identity_validation
        )

    @staticmethod
    def _decode_bgr(image_bytes: bytes) -> Optional[np.ndarray]:
        try:
            with Image.open(io.BytesIO(image_bytes)) as img:
                rgb = img.convert("RGB")
                return cv2.cvtColor(np.array(rgb, dtype=np.uint8), cv2.COLOR_RGB2BGR)
        except Exception:
            return None

    @staticmethod
    def _background_similarity(orig_bgr: np.ndarray, gen_bgr: np.ndarray) -> float:
        """Compare outer border regions (corners & lower edges) via HSV histogram correlation."""
        h, w = 256, 256
        a = cv2.resize(orig_bgr, (w, h))
        b = cv2.resize(gen_bgr, (w, h))

        mask = np.zeros((h, w), dtype=np.uint8)
        border = 28
        mask[:, :border] = 255
        mask[:, w - border :] = 255
        mask[h - border :, :] = 255

        hsv_a = cv2.cvtColor(a, cv2.COLOR_BGR2HSV)
        hsv_b = cv2.cvtColor(b, cv2.COLOR_BGR2HSV)
        hist_a = cv2.calcHist([hsv_a], [0, 1], mask, [24, 24], [0, 180, 0, 256])
        hist_b = cv2.calcHist([hsv_b], [0, 1], mask, [24, 24], [0, 180, 0, 256])
        cv2.normalize(hist_a, hist_a, 0, 1, cv2.NORM_MINMAX)
        cv2.normalize(hist_b, hist_b, 0, 1, cv2.NORM_MINMAX)
        corr = float(cv2.compareHist(hist_a, hist_b, cv2.HISTCMP_CORREL))
        return max(0.0, min(1.0, (corr + 1.0) / 2.0))

    @staticmethod
    def _hair_region_change_score(orig_bgr: np.ndarray, gen_bgr: np.ndarray) -> float:
        """Measure normalized L1 difference in the upper hair crown band (top 35% of frame)."""
        h, w = 256, 256
        a = cv2.resize(orig_bgr, (w, h))[: int(h * 0.38), int(w * 0.15) : int(w * 0.85)]
        b = cv2.resize(gen_bgr, (w, h))[: int(h * 0.38), int(w * 0.15) : int(w * 0.85)]
        diff = np.mean(np.abs(a.astype(np.float32) - b.astype(np.float32))) / 255.0
        return round(float(diff), 4)

    @staticmethod
    def _face_crop_cosine_similarity(
        orig_bgr: np.ndarray,
        gen_bgr: np.ndarray,
        orig_box,
        gen_box,
    ) -> Optional[float]:
        """
        Compute ephemeral cosine similarity between normalized inner-face crops (never stored).
        Uses central facial region (eyes/nose/mouth) excluding forehead hair overlap.
        """
        if not orig_box or not gen_box:
            return None
        try:
            def _extract_vec(img: np.ndarray, box) -> np.ndarray:
                ih, iw = img.shape[:2]
                x1 = max(0, box.x + int(box.width * 0.12))
                x2 = min(iw, box.x + int(box.width * 0.88))
                y1 = max(0, box.y + int(box.height * 0.25))
                y2 = min(ih, box.y + int(box.height * 0.92))
                crop = img[y1:y2, x1:x2]
                if crop.size == 0:
                    return np.zeros(1, dtype=np.float32)
                gray = cv2.cvtColor(cv2.resize(crop, (64, 64)), cv2.COLOR_BGR2GRAY).astype(np.float32)
                gray = (gray - np.mean(gray)) / (np.std(gray) + 1e-6)
                # Combine spatial gradient histogram + normalized luminance
                gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
                gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
                vec = np.concatenate([gray.flatten(), gx.flatten(), gy.flatten()])
                norm = np.linalg.norm(vec)
                return vec / (norm + 1e-8)

            v1 = _extract_vec(orig_bgr, orig_box)
            v2 = _extract_vec(gen_bgr, gen_box)
            if v1.shape != v2.shape or v1.size <= 1:
                return None
            return round(float(np.dot(v1, v2)), 4)
        except Exception:
            return None

    def validate(
        self,
        original_image_bytes: bytes,
        generated_image_bytes: bytes,
        is_mock: bool = False,
        consent_for_identity_check: bool = False,
    ) -> QualityValidationReport:
        passed: List[str] = []
        warnings: List[str] = []
        failures: List[str] = []
        metrics: Dict[str, Any] = {}

        # 1. Valid format & decode
        gen_bgr = self._decode_bgr(generated_image_bytes)
        if gen_bgr is None:
            return QualityValidationReport(
                is_valid=False,
                failure_reasons=["Generated output is not a valid decodable image."],
                recommend_regeneration=True,
            )
        passed.append("valid_image_decode")

        # 2. Sufficient resolution
        gh, gw = gen_bgr.shape[:2]
        metrics["width"] = gw
        metrics["height"] = gh
        if gw < settings.MIN_IMAGE_DIM or gh < settings.MIN_IMAGE_DIM:
            failures.append(f"Generated image resolution too low ({gw}x{gh}).")
        else:
            passed.append("sufficient_resolution")

        # 3. Artifact / blank frame check
        gray = cv2.cvtColor(gen_bgr, cv2.COLOR_BGR2GRAY)
        std_dev = float(np.std(gray))
        lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        metrics["contrast_std"] = round(std_dev, 2)
        metrics["sharpness_var"] = round(lap_var, 2)
        if std_dev < 10.0:
            failures.append("Generated image appears blank or severely corrupted.")
        else:
            passed.append("no_blank_frame_artifacts")

        # 4. Single detectable face check
        gen_det = self.face_detector.detect(gen_bgr)
        metrics["generated_face_count"] = gen_det.face_count
        if gen_det.face_count == 0:
            failures.append("No detectable face found in the generated image.")
        elif gen_det.face_count > 1:
            failures.append(f"Multiple faces ({gen_det.face_count}) found in the generated image.")
        else:
            passed.append("single_face_detected")

        # 5. Compare against original photo (geometry, background, hair change, optional cosine similarity)
        orig_bgr = self._decode_bgr(original_image_bytes)
        needs_review = False
        recommend_regen = False

        if orig_bgr is not None and gen_det.face_count == 1:
            orig_det = self.face_detector.detect(orig_bgr)
            orig_lm = self.landmark_service.extract(orig_bgr, orig_det.primary_box)
            gen_lm = self.landmark_service.extract(gen_bgr, gen_det.primary_box)

            if orig_lm.is_valid and gen_lm.is_valid:
                lw_delta = abs(
                    orig_lm.measurements.get("face_length_to_width_ratio", 1.3)
                    - gen_lm.measurements.get("face_length_to_width_ratio", 1.3)
                )
                jaw_delta = abs(
                    orig_lm.measurements.get("jaw_to_cheekbone_ratio", 0.8)
                    - gen_lm.measurements.get("jaw_to_cheekbone_ratio", 0.8)
                )
                metrics["landmark_lw_ratio_delta"] = round(lw_delta, 4)
                metrics["landmark_jaw_ratio_delta"] = round(jaw_delta, 4)

                if lw_delta > 0.22 or jaw_delta > 0.16:
                    warnings.append(
                        "Detected facial geometry shifted noticeably compared to the original photo."
                    )
                    needs_review = True
                    recommend_regen = True
                else:
                    passed.append("facial_geometry_consistent")

            bg_sim = self._background_similarity(orig_bgr, gen_bgr)
            metrics["background_similarity"] = round(bg_sim, 4)
            if bg_sim < 0.45:
                warnings.append("Background appearance changed noticeably from the original photograph.")
                needs_review = True
            else:
                passed.append("background_preserved")

            hair_delta = self._hair_region_change_score(orig_bgr, gen_bgr)
            metrics["hair_region_change"] = hair_delta
            if hair_delta < 0.008 and not is_mock:
                warnings.append("Minimal visible hairstyle change detected; consider regenerating.")
                needs_review = True
            else:
                passed.append("hairstyle_modification_visible")

            if self.enable_identity_validation and consent_for_identity_check and orig_det.primary_box and gen_det.primary_box:
                cos_sim = self._face_crop_cosine_similarity(
                    orig_bgr, gen_bgr, orig_det.primary_box, gen_det.primary_box
                )
                if cos_sim is not None:
                    metrics["ephemeral_identity_cosine_similarity"] = cos_sim
                    if cos_sim < 0.42:
                        warnings.append(
                            "Generated face similarity appears lower than expected. Review carefully or regenerate."
                        )
                        needs_review = True
                        recommend_regen = True
                    else:
                        passed.append("identity_similarity_checked")

        is_valid = len(failures) == 0
        if not is_valid:
            recommend_regen = True

        return QualityValidationReport(
            is_valid=is_valid,
            passed_checks=passed,
            warnings=warnings,
            failure_reasons=failures,
            needs_review=needs_review,
            recommend_regeneration=recommend_regen,
            metrics=metrics,
        )
