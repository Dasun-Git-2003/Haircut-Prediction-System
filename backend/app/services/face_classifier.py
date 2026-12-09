"""Face shape classification service (geometry-based + optional trained ML classifier interface)."""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from app.config import settings

logger = logging.getLogger(__name__)

VALID_FACE_SHAPES = ("Oval", "Round", "Square", "Heart", "Diamond", "Oblong")


@dataclass
class FaceShapeClassification:
    """
    Styling estimate of face shape.
    Does NOT report fabricated confidence percentages; instead surfaces `uncertain` and
    `alternative_shapes` so the user can review or manually override the estimate.
    """

    face_shape: str
    alternative_shapes: List[str] = field(default_factory=list)
    uncertain: bool = False
    classification_method: str = "geometry_rules"
    reasoning: str = ""
    disclaimer: str = (
        "Face shape classification is a styling guideline based on 2D facial proportions, "
        "not a scientific measurement. You can adjust it anytime."
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "face_shape": self.face_shape,
            "alternative_shapes": self.alternative_shapes,
            "uncertain": self.uncertain,
            "classification_method": self.classification_method,
            "reasoning": self.reasoning,
            "disclaimer": self.disclaimer,
        }


class GeometryFaceShapeClassifier:
    """
    Configurable facial-proportion rule classifier for:
    Oval, Round, Square, Heart, Diamond, Oblong.
    """

    def __init__(
        self,
        oblong_ratio_threshold: float = 1.48,
        short_ratio_threshold: float = 1.18,
        strong_jaw_ratio: float = 0.82,
        narrow_jaw_ratio: float = 0.74,
        narrow_forehead_ratio: float = 0.84,
        wide_forehead_ratio: float = 0.90,
        angular_jaw_max_deg: float = 136.0,
    ):
        self.oblong_ratio_threshold = oblong_ratio_threshold
        self.short_ratio_threshold = short_ratio_threshold
        self.strong_jaw_ratio = strong_jaw_ratio
        self.narrow_jaw_ratio = narrow_jaw_ratio
        self.narrow_forehead_ratio = narrow_forehead_ratio
        self.wide_forehead_ratio = wide_forehead_ratio
        self.angular_jaw_max_deg = angular_jaw_max_deg

    def classify(
        self,
        measurements: Dict[str, float],
        head_rotation_uncertain: bool = False,
    ) -> FaceShapeClassification:
        lw = float(measurements.get("face_length_to_width_ratio", 1.32))
        fc = float(measurements.get("forehead_to_cheekbone_ratio", 0.88))
        jc = float(measurements.get("jaw_to_cheekbone_ratio", 0.80))
        chin_w = float(measurements.get("chin_width", 0.45))
        jaw_angle = float(measurements.get("jaw_angle", 136.0))
        jf = float(measurements.get("jaw_to_forehead_ratio", jc / max(0.1, fc)))

        # Compute deterministic geometry fit scores for each shape (used internally for ranking, NOT shown as fake %)
        scores: Dict[str, float] = {shape: 0.0 for shape in VALID_FACE_SHAPES}

        # Oblong: noticeably longer than wide, balanced widths
        if lw >= self.oblong_ratio_threshold:
            scores["Oblong"] += 3.0 + min(2.0, (lw - self.oblong_ratio_threshold) * 6.0)
        elif lw >= 1.40:
            scores["Oblong"] += 1.4

        # Round: shorter length-to-width ratio + softer jaw angle + fuller cheeks
        if lw <= self.short_ratio_threshold:
            scores["Round"] += 2.6 + min(2.0, (self.short_ratio_threshold - lw) * 6.0)
        elif lw <= 1.25:
            scores["Round"] += 1.2
        if jaw_angle >= 140.0:
            scores["Round"] += 1.1
        if jc < self.strong_jaw_ratio:
            scores["Round"] += 0.6

        # Square: balanced/shorter length + wide, angular jawline close to forehead/cheekbone width
        if jc >= self.strong_jaw_ratio:
            scores["Square"] += 2.0 + min(1.5, (jc - self.strong_jaw_ratio) * 8.0)
        if jaw_angle <= self.angular_jaw_max_deg:
            scores["Square"] += 1.5
        if 1.10 <= lw <= 1.35:
            scores["Square"] += 0.9
        if abs(fc - jc) <= 0.09:
            scores["Square"] += 0.7

        # Heart: forehead noticeably wider than jaw + tapered/narrower chin
        if fc >= self.wide_forehead_ratio and jf <= 0.88:
            scores["Heart"] += 2.6
        if (fc - jc) >= 0.10:
            scores["Heart"] += 1.5 + min(1.5, (fc - jc - 0.10) * 10.0)
        if chin_w <= 0.44:
            scores["Heart"] += 0.9

        # Diamond: cheekbones distinctly widest point, narrower forehead AND narrower jaw
        if fc <= self.narrow_forehead_ratio and jc <= self.narrow_jaw_ratio + 0.04:
            scores["Diamond"] += 3.0
        if (1.0 - fc) >= 0.14 and (1.0 - jc) >= 0.18:
            scores["Diamond"] += 1.6
        if chin_w <= 0.43:
            scores["Diamond"] += 0.8

        # Oval: balanced proportions (length ~1.28-1.45x width), gently tapered jaw, moderate angles
        if 1.24 <= lw <= 1.46:
            scores["Oval"] += 2.4
        if 0.74 <= jc <= 0.86:
            scores["Oval"] += 1.0
        if 0.82 <= fc <= 0.95:
            scores["Oval"] += 0.9
        if 132.0 <= jaw_angle <= 148.0:
            scores["Oval"] += 0.6

        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        top_shape, top_score = ranked[0]
        second_shape, second_score = ranked[1]

        margin = top_score - second_score
        uncertain = head_rotation_uncertain or margin < 0.65
        alternatives = [shape for shape, sc in ranked[1:3] if (top_score - sc) <= 1.25]

        reason_map = {
            "Oval": f"Balanced length-to-width proportion ({lw:.2f}) with a gently tapered jawline.",
            "Round": f"Compact length-to-width ratio ({lw:.2f}) with fuller cheekbones and softer jaw contours.",
            "Square": f"Strong jawline-to-cheekbone width ({jc:.2f}) and defined jaw angle ({jaw_angle:.0f}°).",
            "Heart": f"Forehead width ({fc:.2f}) is broader than the jawline ({jc:.2f}), tapering smoothly toward the chin.",
            "Diamond": f"Cheekbones are the widest point relative to both forehead ({fc:.2f}) and jawline ({jc:.2f}).",
            "Oblong": f"Elongated face length-to-width ratio ({lw:.2f}) with balanced facial widths.",
        }

        return FaceShapeClassification(
            face_shape=top_shape,
            alternative_shapes=alternatives,
            uncertain=uncertain,
            classification_method="geometry_rules",
            reasoning=reason_map[top_shape],
        )


class FaceClassifierService:
    """
    Unified face shape classifier:
    Uses a validated trained scikit-learn/XGBoost model if present at CUSTOM_FACE_CLASSIFIER_PATH;
    otherwise uses the configurable GeometryFaceShapeClassifier.
    """

    def __init__(self, custom_model_path: Optional[str] = None):
        self.geometry_classifier = GeometryFaceShapeClassifier()
        self.custom_model_path = custom_model_path or settings.CUSTOM_FACE_CLASSIFIER_PATH
        self._ml_bundle = self._try_load_ml_model(self.custom_model_path)

    @staticmethod
    def _try_load_ml_model(path: str) -> Optional[Dict[str, Any]]:
        if not path or not os.path.exists(path):
            return None
        try:
            import joblib
            bundle = joblib.load(path)
            if isinstance(bundle, dict) and "model" in bundle and "classes" in bundle:
                logger.info("Loaded trained face shape ML classifier from %s", path)
                return bundle
        except Exception as exc:
            logger.warning("Could not load custom face classifier at %s: %s", path, exc)
        return None

    def classify(
        self,
        measurements: Dict[str, float],
        feature_vector: Optional[List[float]] = None,
        head_rotation_uncertain: bool = False,
    ) -> FaceShapeClassification:
        if self._ml_bundle is not None and feature_vector:
            try:
                model = self._ml_bundle["model"]
                classes = list(self._ml_bundle["classes"])
                scaler = self._ml_bundle.get("scaler")
                x = [feature_vector]
                if scaler is not None:
                    x = scaler.transform(x)
                pred = model.predict(x)[0]
                shape = str(pred) if str(pred) in VALID_FACE_SHAPES else classes[int(pred)]
                alternatives: List[str] = []
                uncertain = head_rotation_uncertain
                if hasattr(model, "predict_proba"):
                    probs = model.predict_proba(x)[0]
                    order = sorted(range(len(probs)), key=lambda i: probs[i], reverse=True)
                    if len(order) > 1 and (probs[order[0]] - probs[order[1]]) < 0.15:
                        uncertain = True
                    alternatives = [str(classes[i]) for i in order[1:3] if str(classes[i]) != shape]
                return FaceShapeClassification(
                    face_shape=shape,
                    alternative_shapes=alternatives,
                    uncertain=uncertain,
                    classification_method="trained_ml_model",
                    reasoning="Estimated by trained facial geometry ML classifier from normalized MediaPipe features.",
                )
            except Exception as exc:
                logger.warning("Custom ML face classifier failed, falling back to geometry rules: %s", exc)

        return self.geometry_classifier.classify(
            measurements=measurements,
            head_rotation_uncertain=head_rotation_uncertain,
        )
