# StyleMorph AI — Virtual Try-On Generation Architecture

## Core Identity Preservation Guarantee

StyleMorph AI enforces three non-negotiable engineering invariants for virtual try-on:

1. **Always Reference the Original Portrait:** Every image editing request reads `session.original_image_asset_id` (the unchanged EXIF-normalized original photograph). Generated image 1 is **never** passed as the input for generated image 2.
2. **Independent Parallel Requests:** Each recommended hairstyle triggers its own independent `TryOnGenerationRequest` bounded by `MAX_GENERATION_CONCURRENCY` via `asyncio.Semaphore`. The model is explicitly instructed never to create a multi-style collage.
3. **Strict Output Validation:** `extract_image_from_gemini_response()` validates that Gemini returned binary `inline_data` that decodes via Pillow with valid dimensions (`>= 64x64`). Text-only responses are **always** rejected as `GeminiImageGenerationError`, never treated as a successful generation, and never silently substituted with stock/generic photos in `AI_MODE=gemini`.

## Provider Interface

`backend/app/services/image_generator.py` exposes the abstract `ImageGenerationProvider` interface:
- `GeminiImageProvider`: Uses Google GenAI SDK (`client.models.generate_content`) with `response_modalities=["IMAGE", "TEXT"]`, configurable `GEMINI_IMAGE_MODEL`, timeouts, rate-limit detection (`429 RESOURCE_EXHAUSTED`), and exponential backoff retries.
- `MockImageProvider`: Active **only** when `AI_MODE=mock` or `IMAGE_GENERATION_PROVIDER=mock`. Renders a clearly labelled `"MOCK DEMO PREVIEW"` image from the user's portrait so developers can test the full UX without spending paid Gemini credits.

## Custom Hairstyle Reference Guidance

When a user supplies an optional hairstyle reference photograph on `/custom-tryon`, `GeminiService.edit_hairstyle_image()` passes `[original_portrait_part, reference_hairstyle_part, prompt]` and appends an explicit guardrail instructing the model to use the second image **strictly** as hairstyle shape/texture guidance and never copy the reference person's face, skin tone, or identity.

## Optional Hair Segmentation (`backend/app/services/hair_segmentation.py`)

Gated by `ENABLE_HAIR_SEGMENTATION=false` by default so CPU-only deployments run cleanly without a GPU. When enabled, computes a protected-face mask from MediaPipe landmarks and an expanded crown mask for providers that support explicit mask-based inpainting (`supports_explicit_mask = True`).

## Post-Generation Quality Validation (`backend/app/services/quality_validator.py`)

Every generated photograph undergoes automated validation before being persisted as `COMPLETED`:
- Image decode & minimum resolution check
- Blank/corrupt artifact check (pixel luminance standard deviation)
- Single detectable face check
- Facial landmark length-to-width and jaw-to-cheekbone ratio drift check vs. original
- Outer-border background HSV histogram preservation check
- Upper crown hair-region visible modification check
- Optional consent-based ephemeral inner-face cosine similarity check (`ENABLE_IDENTITY_VALIDATION=true`, never persisted in MongoDB)
