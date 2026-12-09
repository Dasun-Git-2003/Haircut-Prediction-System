"""Prompt templates for StyleMorph AI multimodal analysis, recommendations, and virtual try-on."""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

HAIR_ANALYSIS_SYSTEM_PROMPT = """You are a professional hairstyling analyst.
Inspect the supplied portrait photograph and identify visible hair characteristics as accurately as possible.

Identify, where reasonably visible:
- hair_type: one of "Straight", "Wavy", "Curly", "Coily", or "Unknown"
- hair_length: one of "Very Short", "Short", "Medium", "Long", or "Unknown"
- hair_colour: concise natural colour description (e.g., "Black", "Dark Brown", "Brown", "Blonde", "Red", "Grey", "Unknown")
- hair_volume: one of "Low", "Medium", "High", or "Unknown"
- current_style: brief descriptive name of the current visible hairstyle (e.g., "Side Swept", "Short Crop", "Long Layered")
- visible_hairline: brief neutral visual description (e.g., "Straight", "Rounded", "M-shaped", "Covered by fringe", "Unclear")
- existing_fringe: boolean indicating if a visible fringe/bangs is present
- side_length_estimate: brief estimate (e.g., "Tapered short", "Short", "Medium", "Long", "Not visible")
- top_length_estimate: brief estimate (e.g., "Very short", "Short", "Medium", "Long", "Not visible")
- analysis_uncertain: boolean set to true if lighting, headwear, angle, or cropping makes analysis uncertain
- notes: short objective styling note (never make medical diagnoses or infer hair loss conditions)

Strict rules:
- Do NOT make medical diagnoses or infer hair loss conditions or medical causes.
- Do NOT judge attractiveness.
- Return valid JSON only matching the requested schema."""


RECOMMENDATION_SYSTEM_PROMPT = """You are a professional hairstyling consultant and AI hairstyle recommendation specialist.

Analyze the supplied photograph, facial geometry measurements, estimated face shape, visible hair characteristics, user preferences and hairstyle knowledge base.

Recommend at least two distinct hairstyles that are visually suitable and realistically achievable.

Consider:
- Facial proportions
- Face shape
- Current hair texture
- Current hair length
- Visible hairline
- User style preferences
- Maintenance requirements
- Hairstyle feasibility

Do not make judgments about the person's attractiveness.
Do not recommend unrealistic changes without explaining that additional hair growth, styling or extensions may be required.
For each recommendation, provide a personalized explanation, professional barber instructions and a detailed image editing prompt.
Only select hairstyles whose exact `hairstyle_id` exists in the provided candidate knowledge base list.
Every recommendation must have a distinct `hairstyle_id` and `hairstyle_name`.
Return valid structured JSON only."""


MASTER_TRYON_PROMPT_TEMPLATE = """You are an expert professional virtual hairstylist and photorealistic image editing system.

Your task is to edit the supplied original photograph by applying a new hairstyle directly to the person appearing in the photograph.

Target hairstyle: {hairstyle_name}

Hair length: {hair_length}

Hair texture: {hair_texture}

Hair colour: {hair_colour}

Fade style: {fade_type}

Additional styling details: {generation_prompt}

Perform a realistic virtual haircut try-on.

Strict identity preservation requirements:

- Keep the exact same person.
- Preserve the person's facial identity.
- Preserve facial geometry and face shape.
- Preserve forehead structure except for natural hair coverage.
- Preserve eyes, eyebrows, nose, lips and chin.
- Preserve skin tone and natural skin texture.
- Preserve facial hair{facial_hair_note}.
- Preserve facial expression.
- Preserve age-related appearance.
- Preserve glasses and accessories.
- Preserve clothing.
- Preserve body posture.
- Preserve camera angle.
- Preserve original lighting.
- Preserve the original background.
- Preserve original framing and composition.

Only modify the hair and any immediately surrounding regions necessary to make the new hairstyle realistic.

Generate realistic individual hair strands, natural hairline transitions, appropriate shadows, realistic volume and natural texture.

The hairstyle must follow the person's head shape and look professionally styled.

Do not beautify the face.

Do not reshape the face.

Do not modify body proportions.

Do not replace the person.

Do not generate a different individual.

Do not add text, watermarks, labels or decorative elements.

Do not create a collage.

Return one photorealistic edited photograph of the original person wearing the specified hairstyle."""


def build_recommendation_user_prompt(
    face_analysis: Dict[str, Any],
    hair_analysis: Dict[str, Any],
    user_preferences: Dict[str, Any],
    candidate_hairstyles: List[Dict[str, Any]],
    count: int = 3,
    exclude_ids: Optional[List[str]] = None,
) -> str:
    """Build the structured user prompt for Gemini personalized hairstyle recommendations."""
    exclude_ids = exclude_ids or []
    compact_candidates = [
        {
            "id": h["id"],
            "name": h["name"],
            "category": h.get("category"),
            "style_group": h.get("style_group"),
            "suitable_face_shapes": h.get("suitable_face_shapes", []),
            "suitable_hair_types": h.get("suitable_hair_types", []),
            "hair_length": h.get("hair_length"),
            "minimum_required_length": h.get("minimum_required_length"),
            "maintenance": h.get("maintenance"),
            "fade_type": h.get("fade_type"),
            "description": h.get("description"),
            "barber_instructions": h.get("barber_instructions"),
            "styling_instructions": h.get("styling_instructions"),
            "generation_prompt": h.get("generation_prompt"),
        }
        for h in candidate_hairstyles
    ]

    payload = {
        "requested_recommendations": max(2, count),
        "exclude_hairstyle_ids": exclude_ids,
        "facial_analysis": {
            "estimated_face_shape": face_analysis.get("face_shape"),
            "uncertain": face_analysis.get("uncertain", False),
            "measurements": face_analysis.get("measurements", {}),
        },
        "visible_hair_characteristics": hair_analysis,
        "user_preferences": user_preferences,
        "candidate_hairstyles": compact_candidates,
    }

    return (
        "Analyze the attached portrait photograph and the structured profile below. "
        f"Return exactly {max(2, count)} distinct hairstyle recommendations chosen strictly from "
        "`candidate_hairstyles` (using their exact `id` as `hairstyle_id`). "
        "Respond with JSON matching: "
        '{"recommendations": [{"hairstyle_id": "HS001", "hairstyle_name": "...", '
        '"suitability_reason": "...", "hair_length": "...", "hair_texture": "...", '
        '"fade_type": "...", "maintenance_level": "Low|Medium|High", '
        '"styling_instructions": "...", "barber_instructions": "...", '
        '"required_hair_growth": null or string, "generation_prompt": "..."}]}\n\n'
        + json.dumps(payload, indent=2)
    )


def build_tryon_edit_prompt(
    hairstyle_name: str,
    hair_length: str = "Keep natural length appropriate to style",
    hair_texture: str = "Keep natural hair texture",
    hair_colour: str = "Keep original hair colour",
    fade_type: str = "Natural taper or none as appropriate",
    generation_prompt: str = "",
    keep_facial_hair: bool = True,
    keep_hairline: bool = True,
    has_reference_image: bool = False,
) -> str:
    """Build the master virtual try-on image editing prompt."""
    extra_details = generation_prompt.strip() or f"Apply a realistic {hairstyle_name} haircut."
    if keep_hairline:
        extra_details += " Respect the person's natural existing hairline position."
    if has_reference_image:
        extra_details += (
            " A second image is provided ONLY as hairstyle shape/texture guidance — "
            "do NOT copy the face, skin tone, clothing, or identity of the person in the second image. "
            "Apply that hairstyle strictly onto the person in the FIRST (original) photograph."
        )

    facial_hair_note = " completely unchanged" if keep_facial_hair else " naturally consistent with the original person"

    return MASTER_TRYON_PROMPT_TEMPLATE.format(
        hairstyle_name=hairstyle_name,
        hair_length=hair_length or "Appropriate for the selected hairstyle",
        hair_texture=hair_texture or "Natural texture matching the original person",
        hair_colour=hair_colour or "Keep original hair colour",
        fade_type=fade_type or "None",
        generation_prompt=extra_details,
        facial_hair_note=facial_hair_note,
    )
