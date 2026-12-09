"""Hair characteristics analysis service using Gemini multimodal LLM (with mock dev mode)."""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

import cv2
import numpy as np

from app.config import Settings, settings
from app.services.gemini_service import GeminiService, GeminiServiceError

logger = logging.getLogger(__name__)


class HairAnalysisService:
    """
    Analyzes visible hair characteristics from the original portrait photo.
    - In `gemini` mode: uses Gemini multimodal LLM and returns structured JSON.
    - In `mock` mode: returns deterministic visual heuristic estimates clearly marked as mock/uncertain
      so users can review and edit them.
    Never makes medical diagnoses or infers hair loss conditions.
    """

    def __init__(self, gemini_service: Optional[GeminiService] = None, app_settings: Optional[Settings] = None):
        self.settings = app_settings or settings
        self.gemini = gemini_service or GeminiService(self.settings)

    async def analyze(
        self,
        image_bytes: bytes,
        mime_type: str = "image/jpeg",
        cv_bgr_image: Optional[np.ndarray] = None,
    ) -> Dict[str, Any]:
        if self.settings.AI_MODE == "gemini":
            try:
                result = await self.gemini.analyze_hair_characteristics(
                    image_bytes=image_bytes,
                    mime_type=mime_type,
                )
                payload = result.model_dump()
                payload["source"] = "gemini"
                return payload
            except GeminiServiceError as exc:
                logger.warning("Gemini hair analysis failed, falling back to basic color estimate: %s", exc)
                fallback = self._basic_visual_estimate(cv_bgr_image)
                fallback["analysis_uncertain"] = True
                fallback["source"] = "fallback_estimate"
                fallback["notes"] = (
                    "Automated AI hair analysis was temporarily unavailable. "
                    "Please review and adjust your hair characteristics below."
                )
                return fallback

        # Mock mode: deterministic visual estimate for development without API spend
        mock_result = self._basic_visual_estimate(cv_bgr_image)
        mock_result["source"] = "mock"
        return mock_result

    @staticmethod
    def _basic_visual_estimate(cv_bgr_image: Optional[np.ndarray]) -> Dict[str, Any]:
        """Lightweight color brightness heuristic for mock/fallback mode."""
        hair_colour = "Dark Brown"
        if cv_bgr_image is not None and cv_bgr_image.size > 0:
            h, w = cv_bgr_image.shape[:2]
            top_roi = cv_bgr_image[int(h * 0.05) : int(h * 0.28), int(w * 0.25) : int(w * 0.75)]
            if top_roi.size > 0:
                hsv = cv2.cvtColor(top_roi, cv2.COLOR_BGR2HSV)
                mean_v = float(np.mean(hsv[:, :, 2]))
                mean_s = float(np.mean(hsv[:, :, 1]))
                if mean_v < 58:
                    hair_colour = "Black"
                elif mean_v < 105:
                    hair_colour = "Dark Brown"
                elif mean_v < 155 and mean_s > 45:
                    hair_colour = "Brown"
                elif mean_v >= 155 and mean_s < 40:
                    hair_colour = "Grey"
                else:
                    hair_colour = "Blonde"

        return {
            "hair_type": "Wavy",
            "hair_length": "Medium",
            "hair_colour": hair_colour,
            "hair_volume": "Medium",
            "current_style": "Side Swept",
            "visible_hairline": "Natural",
            "existing_fringe": False,
            "side_length_estimate": "Short",
            "top_length_estimate": "Medium",
            "analysis_uncertain": False,
            "notes": "Estimated in development mock mode. You can edit any field before generating styles.",
        }
