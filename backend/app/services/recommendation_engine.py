"""Hybrid hairstyle recommendation engine: deterministic knowledge base ranking + Gemini multimodal reasoning."""
from __future__ import annotations

import json
import logging
import os
from functools import lru_cache
from typing import Any, Dict, List, Optional

from app.config import Settings, settings
from app.services.gemini_service import GeminiService, GeminiServiceError

logger = logging.getLogger(__name__)

LENGTH_ORDER = {
    "very short": 1,
    "short": 2,
    "medium": 3,
    "long": 4,
}


@lru_cache(maxsize=1)
def load_hairstyles_kb(path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Load the structured hairstyle knowledge base JSON (50+ distinct styles)."""
    candidates = [
        path,
        os.path.abspath(os.path.join(os.path.dirname(__file__), "../../data/hairstyles.json")),
        os.path.abspath(os.path.join(os.getcwd(), "data/hairstyles.json")),
        os.path.abspath(os.path.join(os.getcwd(), "backend/data/hairstyles.json")),
    ]
    for candidate in candidates:
        if candidate and os.path.exists(candidate):
            with open(candidate, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, list) and len(data) >= 50:
                return data
    raise FileNotFoundError("Could not locate backend/data/hairstyles.json with >=50 hairstyles.")


def _norm(val: Optional[str]) -> str:
    return (val or "").strip().lower()


def compute_growth_requirement(current_length: str, required_length: str) -> Optional[str]:
    cur = LENGTH_ORDER.get(_norm(current_length), 2)
    req = LENGTH_ORDER.get(_norm(required_length), 2)
    diff = req - cur
    if diff <= 0:
        return None
    if diff == 1:
        return f"May require ~6-10 weeks of additional hair growth to reach {required_length.lower()} length."
    return f"Requires substantial additional hair growth (or styling extensions) to reach {required_length.lower()} length."


class RecommendationEngine:
    """
    Hybrid recommendation engine:
    1. Deterministically filters and ranks the 55-style knowledge base using face shape, hair characteristics,
       and user preferences (without imposing gender assumptions unless user selects a category).
    2. In `gemini` mode, sends top ranked candidates + portrait + analysis + preferences to Gemini multimodal LLM
       with strict Pydantic validation, unknown-ID rejection, and duplicate rejection.
    3. Falls back cleanly to deterministic recommendations if Gemini fails or in `mock` mode.
    """

    def __init__(
        self,
        gemini_service: Optional[GeminiService] = None,
        app_settings: Optional[Settings] = None,
        kb_path: Optional[str] = None,
    ):
        self.settings = app_settings or settings
        self.gemini = gemini_service or GeminiService(self.settings)
        self.hairstyles = load_hairstyles_kb(kb_path)
        self._by_id = {h["id"]: h for h in self.hairstyles}

    def get_all_hairstyles(self) -> List[Dict[str, Any]]:
        return list(self.hairstyles)

    def get_hairstyle_by_id(self, hairstyle_id: str) -> Optional[Dict[str, Any]]:
        return self._by_id.get(hairstyle_id)

    def search_hairstyles(
        self,
        q: Optional[str] = None,
        face_shape: Optional[str] = None,
        hair_type: Optional[str] = None,
        hair_length: Optional[str] = None,
        category: Optional[str] = None,
        style_group: Optional[str] = None,
        maintenance: Optional[str] = None,
        fade_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        results = list(self.hairstyles)
        if q:
            ql = q.strip().lower()
            results = [
                h for h in results
                if ql in h["name"].lower()
                or ql in h.get("description", "").lower()
                or ql in h.get("category", "").lower()
                or ql in (h.get("fade_type") or "").lower()
            ]
        if face_shape and _norm(face_shape) != "all":
            fs = _norm(face_shape)
            results = [h for h in results if any(_norm(s) == fs for s in h.get("suitable_face_shapes", []))]
        if hair_type and _norm(hair_type) not in ("all", "any"):
            ht = _norm(hair_type)
            results = [h for h in results if any(_norm(t) == ht for t in h.get("suitable_hair_types", []))]
        if hair_length and _norm(hair_length) not in ("all", "any"):
            hl = _norm(hair_length)
            results = [h for h in results if _norm(h.get("hair_length")) == hl]
        if category and _norm(category) not in ("all", "any"):
            cat = _norm(category)
            results = [h for h in results if _norm(h.get("category")) == cat]
        if style_group and _norm(style_group) not in ("all", "all styles", "any"):
            sg = _norm(style_group).replace(" styles", "")
            results = [
                h for h in results
                if _norm(h.get("style_group")) == sg or (sg in ("masculine", "feminine") and _norm(h.get("style_group")) == "unisex")
            ]
        if maintenance and _norm(maintenance) not in ("all", "any"):
            m = _norm(maintenance)
            results = [h for h in results if _norm(h.get("maintenance")) == m]
        if fade_type and _norm(fade_type) not in ("all", "any"):
            ft = _norm(fade_type)
            if ft == "none":
                results = [h for h in results if _norm(h.get("fade_type")) in ("", "none")]
            elif ft == "any fade":
                results = [h for h in results if "fade" in _norm(h.get("fade_type")) or "taper" in _norm(h.get("fade_type"))]
            else:
                results = [h for h in results if ft in _norm(h.get("fade_type"))]
        return results

    def rank_candidates(
        self,
        face_shape: str,
        hair_analysis: Dict[str, Any],
        user_preferences: Dict[str, Any],
        exclude_ids: Optional[List[str]] = None,
        top_n: int = 14,
    ) -> List[Dict[str, Any]]:
        """Deterministic compatibility filtering and scoring."""
        excluded = set(exclude_ids or [])
        prefs = user_preferences or {}

        pref_group = _norm(prefs.get("hairstyle_category") or "All styles")
        pref_length = _norm(prefs.get("preferred_length") or "AI decides")
        pref_style = _norm(prefs.get("preferred_style") or "AI decides")
        pref_maint = _norm(prefs.get("maintenance_level") or "Any")
        pref_texture = _norm(prefs.get("hair_texture") or "Keep natural texture")
        avoid_extreme = bool(prefs.get("avoid_extreme", False))
        prefer_low_maint = bool(prefs.get("prefer_low_maintenance", False))
        immediately_achievable = bool(prefs.get("only_immediately_achievable", False))
        allow_growth = prefs.get("allow_hair_growth", True)

        detected_hair_type = _norm(hair_analysis.get("hair_type"))
        effective_texture = (
            detected_hair_type
            if pref_texture in ("", "keep natural texture", "natural", "ai decides")
            else pref_texture
        )
        current_length = _norm(hair_analysis.get("hair_length") or "medium")
        cur_len_rank = LENGTH_ORDER.get(current_length, 3)

        fs_norm = _norm(face_shape or "oval")
        scored: List[tuple[float, Dict[str, Any]]] = []

        for style in self.hairstyles:
            if style["id"] in excluded:
                continue

            # Hard category group filter ONLY when user explicitly chose one
            sg = _norm(style.get("style_group", "Unisex"))
            if pref_group.startswith("masculine") and sg == "feminine":
                continue
            if pref_group.startswith("feminine") and sg == "masculine":
                continue
            if pref_group.startswith("unisex") and sg != "unisex":
                continue

            if avoid_extreme and _norm(style.get("category")) == "creative":
                continue

            min_req_rank = LENGTH_ORDER.get(_norm(style.get("minimum_required_length")), 2)
            if (immediately_achievable or not allow_growth) and min_req_rank > cur_len_rank:
                continue

            score = 0.0

            # 1. Face shape compatibility (flexible guideline, high weight)
            if any(_norm(s) == fs_norm for s in style.get("suitable_face_shapes", [])):
                score += 3.5
            else:
                score += 0.5  # Flexible, never strictly excluded

            # 2. Hair texture compatibility
            if effective_texture and effective_texture != "unknown":
                if any(_norm(t) == effective_texture for t in style.get("suitable_hair_types", [])):
                    score += 3.0
            else:
                score += 1.0

            # 3. Length preference
            style_len = _norm(style.get("hair_length"))
            if pref_length == "keep current length":
                if style_len == current_length:
                    score += 2.6
            elif pref_length not in ("", "ai decides", "any"):
                if style_len == pref_length:
                    score += 3.0
                elif abs(LENGTH_ORDER.get(style_len, 2) - LENGTH_ORDER.get(pref_length, 2)) == 1:
                    score += 1.0
            else:
                # Slight bonus for immediately achievable lengths
                if min_req_rank <= cur_len_rank:
                    score += 1.2

            # 4. Style preference
            if pref_style not in ("", "ai decides", "any"):
                if _norm(style.get("category")) == pref_style:
                    score += 2.5

            # 5. Maintenance level
            style_maint = _norm(style.get("maintenance"))
            if pref_maint not in ("", "any"):
                if style_maint == pref_maint:
                    score += 2.0
            if prefer_low_maint and style_maint == "low":
                score += 1.5

            # 6. Bonus for exact group match when masculine/feminine chosen
            if pref_group.startswith("masculine") and sg == "masculine":
                score += 0.8
            elif pref_group.startswith("feminine") and sg == "feminine":
                score += 0.8

            scored.append((score, style))

        # If strict filters eliminated too many candidates, relax growth/extreme filter gracefully
        if len(scored) < 4:
            for style in self.hairstyles:
                if style["id"] not in excluded and all(s["id"] != style["id"] for _, s in scored):
                    scored.append((0.1, style))

        scored.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
        return [style for _, style in scored[:top_n]]

    async def recommend(
        self,
        face_analysis: Dict[str, Any],
        hair_analysis: Dict[str, Any],
        user_preferences: Dict[str, Any],
        image_bytes: Optional[bytes] = None,
        mime_type: str = "image/jpeg",
        count: int = 3,
        exclude_ids: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Return at least `max(2, count)` distinct personalized recommendations.
        Uses Gemini multimodal reasoning in `gemini` mode, with deterministic fallback.
        """
        target_count = max(2, count)
        face_shape = face_analysis.get("face_shape", "Oval")
        candidates = self.rank_candidates(
            face_shape=face_shape,
            hair_analysis=hair_analysis,
            user_preferences=user_preferences,
            exclude_ids=exclude_ids,
            top_n=max(14, target_count * 4),
        )

        if self.settings.AI_MODE == "gemini" and image_bytes:
            try:
                gemini_recs = await self.gemini.generate_recommendations(
                    image_bytes=image_bytes,
                    mime_type=mime_type,
                    face_analysis=face_analysis,
                    hair_analysis=hair_analysis,
                    user_preferences=user_preferences,
                    candidate_hairstyles=candidates,
                    count=target_count,
                    exclude_ids=exclude_ids,
                )
                items = []
                for rec in gemini_recs:
                    kb_entry = self._by_id.get(rec.hairstyle_id, {})
                    rec_dict = rec.model_dump()
                    rec_dict["reference_image_url"] = kb_entry.get("reference_image_url")
                    rec_dict["category"] = kb_entry.get("category", "Modern")
                    items.append(rec_dict)
                return {
                    "source": "gemini",
                    "recommendations": items,
                }
            except GeminiServiceError as exc:
                logger.warning("Gemini recommendation engine failed; falling back to deterministic engine: %s", exc)

        # Deterministic engine (used in mock mode or as automatic fallback)
        selected = self._select_diverse_top(candidates, target_count)
        current_length = hair_analysis.get("hair_length") or "Medium"
        hair_texture = (
            user_preferences.get("hair_texture")
            if user_preferences.get("hair_texture") not in (None, "", "Keep natural texture")
            else (hair_analysis.get("hair_type") or "Natural")
        )
        items = []
        for style in selected:
            growth_note = compute_growth_requirement(current_length, style.get("minimum_required_length", "Short"))
            suitability = (
                f"Selected for your estimated {face_shape} face shape and {hair_texture.lower()} hair profile. "
                f"{style['description']} Its {style['maintenance'].lower()}-maintenance structure balances your facial proportions naturally."
            )
            items.append(
                {
                    "hairstyle_id": style["id"],
                    "hairstyle_name": style["name"],
                    "category": style.get("category", "Modern"),
                    "suitability_reason": suitability,
                    "hair_length": style["hair_length"],
                    "hair_texture": hair_texture,
                    "fade_type": style.get("fade_type"),
                    "maintenance_level": style["maintenance"],
                    "styling_instructions": style["styling_instructions"],
                    "barber_instructions": style["barber_instructions"],
                    "required_hair_growth": growth_note,
                    "generation_prompt": style["generation_prompt"],
                    "reference_image_url": style.get("reference_image_url"),
                }
            )

        return {
            "source": "deterministic_fallback" if self.settings.AI_MODE == "gemini" else "deterministic_mock",
            "recommendations": items,
        }

    @staticmethod
    def _select_diverse_top(candidates: List[Dict[str, Any]], count: int) -> List[Dict[str, Any]]:
        """Prefer distinct categories/lengths among the top candidates so recommendations feel meaningfully varied."""
        chosen: List[Dict[str, Any]] = []
        used_categories = set()
        for style in candidates:
            if len(chosen) >= count:
                break
            cat = style.get("category")
            if cat not in used_categories or len(candidates) <= count:
                chosen.append(style)
                used_categories.add(cat)
        for style in candidates:
            if len(chosen) >= count:
                break
            if style not in chosen:
                chosen.append(style)
        return chosen[:count]
