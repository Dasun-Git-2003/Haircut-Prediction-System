"""Comprehensive unit and integration test suite for StyleMorph AI backend."""
from __future__ import annotations

import asyncio
import io
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

# Configure clean isolated test environment BEFORE importing app
os.environ["APP_ENV"] = "test"
os.environ["AI_MODE"] = "mock"
os.environ["IMAGE_GENERATION_PROVIDER"] = "mock"
os.environ["MONGODB_URI"] = ""
os.environ["JWT_SECRET"] = "test-secret-key-for-stylemorph-automated-tests-32chars"
os.environ["LOCAL_STORAGE_DIR"] = str(Path(__file__).resolve().parent / ".test_storage")

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings
from app.database.mongo_store import db_manager
from app.main import app
from app.prompts import build_tryon_edit_prompt
from app.services.face_classifier import GeometryFaceShapeClassifier
from app.services.face_detection import FaceDetectionService
from app.services.facial_landmarks import FacialLandmarkService
from app.services.gemini_service import (
    GeminiImageGenerationError,
    extract_image_from_gemini_response,
    extract_json_payload,
)
from app.services.image_generator import (
    ImageGenerationProvider,
    ImageGeneratorService,
    TryOnGenerationOutput,
    TryOnGenerationRequest,
)
from app.services.image_preprocessing import ImageValidationError, validate_and_preprocess_image
from app.services.recommendation_engine import RecommendationEngine, load_hairstyles_kb
from app.workers.job_runner import job_manager

SAMPLE_PORTRAIT = BACKEND_DIR / "uploads" / "upload_073c77d3_user_photo.jpg"


@pytest.fixture(autouse=True)
def reset_in_memory_db():
    db_manager.backend_type = "in_memory"
    db_manager.db = None
    db_manager.connect()
    yield


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def _make_jpeg_bytes(width: int = 320, height: int = 320, color=(120, 110, 100), noisy: bool = True) -> bytes:
    arr = np.full((height, width, 3), color, dtype=np.uint8)
    if noisy:
        rng = np.random.default_rng(42)
        noise = rng.integers(-35, 35, size=(height, width, 3))
        arr = np.clip(arr.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr, mode="RGB").save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def _portrait_bytes() -> bytes:
    if SAMPLE_PORTRAIT.exists():
        return SAMPLE_PORTRAIT.read_bytes()
    return _make_jpeg_bytes(400, 400)


def _register_and_headers(client: TestClient, email: str, name: str = "Test User") -> dict:
    resp = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": "StrongPassword123!"},
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}", "_auth": resp.json()}


# =============================================================================
# 1. Unit Tests — Image Validation & Preprocessing
# =============================================================================

def test_image_validation_rejects_corrupted_and_unsupported():
    with pytest.raises(ImageValidationError) as exc1:
        validate_and_preprocess_image(b"not an image at all")
    assert exc1.value.code == "UNSUPPORTED_FORMAT"

    with pytest.raises(ImageValidationError) as exc2:
        validate_and_preprocess_image(b"")
    assert exc2.value.code == "EMPTY_FILE"

    # Fake JPEG header with corrupted body
    with pytest.raises(ImageValidationError) as exc3:
        validate_and_preprocess_image(b"\xff\xd8\xff\xe0" + b"corrupt_bytes" * 20)
    assert exc3.value.code == "CORRUPTED_IMAGE"


def test_image_validation_rejects_oversized_and_low_res():
    small_bytes = _make_jpeg_bytes(80, 80)
    with pytest.raises(ImageValidationError) as exc_small:
        validate_and_preprocess_image(small_bytes)
    assert exc_small.value.code == "RESOLUTION_TOO_LOW"

    valid_bytes = _make_jpeg_bytes(320, 320)
    with pytest.raises(ImageValidationError) as exc_big:
        validate_and_preprocess_image(valid_bytes, max_size_bytes=512)
    assert exc_big.value.code == "FILE_TOO_LARGE"


def test_image_preprocessing_valid_portrait():
    bundle = validate_and_preprocess_image(_portrait_bytes())
    assert bundle.width >= 200 and bundle.height >= 200
    assert len(bundle.original_reference_bytes) > 1000
    assert len(bundle.ai_ready_bytes) > 1000
    assert bundle.cv_bgr_image.ndim == 3


# =============================================================================
# 2. Unit Tests — Face Detection, Landmarks & Face Shape Classification
# =============================================================================

def test_face_detection_and_mediapipe_landmarks():
    bundle = validate_and_preprocess_image(_portrait_bytes())
    lm_svc = FacialLandmarkService()
    detector = FaceDetectionService(landmarker_model_path=lm_svc.model_path)

    if SAMPLE_PORTRAIT.exists():
        det = detector.detect(bundle.cv_bgr_image)
        assert det.is_valid is True
        assert det.face_count == 1
        lm = lm_svc.extract(bundle.cv_bgr_image, det.primary_box)
        assert lm.is_valid is True
        for key in (
            "face_length_estimate",
            "forehead_width_estimate",
            "cheekbone_width",
            "jawline_width",
            "chin_width",
            "jaw_angle",
            "face_length_to_width_ratio",
            "forehead_to_cheekbone_ratio",
            "jaw_to_cheekbone_ratio",
            "facial_symmetry_estimate",
        ):
            assert key in lm.measurements
        assert lm.head_orientation is not None

    # Blank noisy image must fail face detection
    no_face_bundle = validate_and_preprocess_image(_make_jpeg_bytes(320, 320))
    det_none = detector.detect(no_face_bundle.cv_bgr_image)
    assert det_none.is_valid is False
    assert det_none.face_count == 0


def test_geometry_face_shape_classifier_categories():
    clf = GeometryFaceShapeClassifier()

    oblong = clf.classify({"face_length_to_width_ratio": 1.58, "forehead_to_cheekbone_ratio": 0.88, "jaw_to_cheekbone_ratio": 0.80, "jaw_angle": 138})
    assert oblong.face_shape == "Oblong"

    round_f = clf.classify({"face_length_to_width_ratio": 1.10, "forehead_to_cheekbone_ratio": 0.88, "jaw_to_cheekbone_ratio": 0.78, "jaw_angle": 148})
    assert round_f.face_shape == "Round"

    square = clf.classify({"face_length_to_width_ratio": 1.24, "forehead_to_cheekbone_ratio": 0.89, "jaw_to_cheekbone_ratio": 0.90, "jaw_angle": 124})
    assert square.face_shape == "Square"

    heart = clf.classify({"face_length_to_width_ratio": 1.32, "forehead_to_cheekbone_ratio": 0.96, "jaw_to_cheekbone_ratio": 0.72, "chin_width": 0.36, "jaw_angle": 139})
    assert heart.face_shape == "Heart"

    diamond = clf.classify({"face_length_to_width_ratio": 1.34, "forehead_to_cheekbone_ratio": 0.78, "jaw_to_cheekbone_ratio": 0.70, "chin_width": 0.38, "jaw_angle": 138})
    assert diamond.face_shape == "Diamond"

    # Must never expose fabricated confidence %
    assert "confidence" not in oblong.to_dict()


# =============================================================================
# 3. Unit Tests — Hairstyle KB, Recommendation Engine, Prompts & Response Extraction
# =============================================================================

def test_hairstyle_knowledge_base_has_50_plus_distinct_styles():
    kb = load_hairstyles_kb()
    assert len(kb) >= 50
    ids = {h["id"] for h in kb}
    names = {h["name"].lower() for h in kb}
    assert len(ids) == len(kb)
    assert len(names) == len(kb)
    for style in kb:
        assert style["barber_instructions"]
        assert style["styling_instructions"]
        assert style["generation_prompt"]
        # Must never contain fabricated external URLs
        ref = style.get("reference_image_url")
        assert ref is None or ref.startswith("/assets/")


def test_recommendation_filtering_and_prompt_builder():
    engine = RecommendationEngine(app_settings=Settings(AI_MODE="mock", APP_ENV="test"))
    ranked = engine.rank_candidates(
        face_shape="Square",
        hair_analysis={"hair_type": "Wavy", "hair_length": "Medium"},
        user_preferences={"hairstyle_category": "Masculine styles", "maintenance_level": "Low"},
        top_n=10,
    )
    assert len(ranked) >= 5
    assert all(r["style_group"] != "Feminine" for r in ranked)

    prompt = build_tryon_edit_prompt(
        hairstyle_name="Textured Crop",
        hair_length="Short",
        hair_texture="Wavy",
        hair_colour="Keep original hair colour",
        fade_type="Low Taper",
        generation_prompt="Choppy short top with tapered sides",
        has_reference_image=True,
    )
    assert "Textured Crop" in prompt
    assert "Keep the exact same person" in prompt
    assert "Do not create a collage" in prompt
    assert "do NOT copy the face" in prompt


def test_gemini_image_response_extraction_rejects_text_only():
    text_only_resp = SimpleNamespace(
        candidates=[SimpleNamespace(content=SimpleNamespace(parts=[SimpleNamespace(text="I cannot edit this", inline_data=None)]))]
    )
    with pytest.raises(GeminiImageGenerationError):
        extract_image_from_gemini_response(text_only_resp)

    valid_img_bytes = _make_jpeg_bytes(256, 256)
    img_resp = SimpleNamespace(
        candidates=[
            SimpleNamespace(
                content=SimpleNamespace(
                    parts=[SimpleNamespace(text=None, inline_data=SimpleNamespace(data=valid_img_bytes, mime_type="image/jpeg"))]
                )
            )
        ]
    )
    out_bytes, mime, _ = extract_image_from_gemini_response(img_resp)
    assert out_bytes == valid_img_bytes
    assert mime == "image/jpeg"
    assert extract_json_payload('```json\n{"a": 1}\n```') == '{"a": 1}'


def test_parallel_batch_always_uses_original_image_independently():
    seen_inputs = []
    orig_bytes = _make_jpeg_bytes(256, 256)
    gen_bytes_1 = _make_jpeg_bytes(256, 256, color=(40, 40, 40))

    class SpyProvider(ImageGenerationProvider):
        provider_name = "spy"

        async def generate_tryon(self, request: TryOnGenerationRequest) -> TryOnGenerationOutput:
            seen_inputs.append((request.hairstyle_name, request.original_image_bytes))
            return TryOnGenerationOutput(
                success=True,
                hairstyle_name=request.hairstyle_name,
                image_bytes=gen_bytes_1,
                mime_type="image/jpeg",
                provider="spy",
                model_name="spy-v1",
            )

    svc = ImageGeneratorService(provider=SpyProvider(), app_settings=Settings(AI_MODE="mock", APP_ENV="test"))
    outputs = asyncio.run(
        svc.generate_batch_from_original(
            original_image_bytes=orig_bytes,
            original_mime_type="image/jpeg",
            items=[
                {"hairstyle_id": "HS001", "hairstyle_name": "Textured Crop", "generation_prompt": "Crop"},
                {"hairstyle_id": "HS003", "hairstyle_name": "Modern Quiff", "generation_prompt": "Quiff"},
            ],
        )
    )
    assert len(outputs) == 2
    assert all(o.success for o in outputs)
    # CRITICAL CHECK: Both requests received the exact original_image_bytes
    assert len(seen_inputs) == 2
    assert all(raw == orig_bytes for _, raw in seen_inputs)


# =============================================================================
# 4. Integration Tests — Auth, Security/IDOR, Full Try-On Pipeline, Partial Retry & Deletion
# =============================================================================

def test_auth_lifecycle_and_token_revocation(client: TestClient):
    auth = _register_and_headers(client, "alice@example.com", "Alice")
    headers = {"Authorization": auth["Authorization"]}
    refresh_tok = auth["_auth"]["refresh_token"]

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    # Refresh token rotation
    ref = client.post("/api/auth/refresh", json={"refresh_token": refresh_tok})
    assert ref.status_code == 200
    new_access = ref.json()["access_token"]
    new_refresh = ref.json()["refresh_token"]

    # Old refresh token must now be rejected
    old_ref = client.post("/api/auth/refresh", json={"refresh_token": refresh_tok})
    assert old_ref.status_code == 401

    # Logout revokes tokens
    out = client.post(
        "/api/auth/logout",
        headers={"Authorization": f"Bearer {new_access}"},
        json={"refresh_token": new_refresh},
    )
    assert out.status_code == 200
    revoked_me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {new_access}"})
    assert revoked_me.status_code == 401


@pytest.mark.skipif(not SAMPLE_PORTRAIT.exists(), reason="Sample portrait file not available")
def test_full_end_to_end_pipeline_and_idor_protection(client: TestClient):
    h_alice = {"Authorization": _register_and_headers(client, "alice2@example.com", "Alice")["Authorization"]}
    h_bob = {"Authorization": _register_and_headers(client, "bob@example.com", "Bob")["Authorization"]}

    # 1. Upload portrait
    up = client.post(
        "/api/images/upload",
        headers=h_alice,
        files={"file": ("portrait.jpg", _portrait_bytes(), "image/jpeg")},
        data={"consent_confirmed": "true"},
    )
    assert up.status_code == 201, up.text
    up_data = up.json()
    session_id = up_data["session_id"]
    orig_image_id = up_data["image_id"]

    # Private image must be rejected without auth/signature, and rejected for Bob
    assert client.get(f"/api/images/{orig_image_id}").status_code == 403
    assert client.get(f"/api/images/{orig_image_id}", headers=h_bob).status_code == 403
    # Signed URL works
    assert client.get(up_data["image_url"]).status_code == 200

    # 2. Facial & Hair Analysis
    an = client.post(f"/api/analysis/{session_id}", headers=h_alice)
    assert an.status_code == 200, an.text
    an_data = an.json()
    assert an_data["face_shape"] in ("Oval", "Round", "Square", "Heart", "Diamond", "Oblong")
    assert "face_length_to_width_ratio" in an_data["facial_measurements"]
    assert an_data["hair_analysis"].get("hair_type")

    # Bob cannot access or patch Alice's analysis
    assert client.get(f"/api/analysis/{session_id}", headers=h_bob).status_code == 403
    assert client.patch(f"/api/analysis/{session_id}", headers=h_bob, json={"face_shape": "Oval"}).status_code == 403

    # Manual override by Alice
    patched = client.patch(
        f"/api/analysis/{session_id}",
        headers=h_alice,
        json={"face_shape": "Oval", "hair_analysis": {"hair_type": "Wavy"}},
    )
    assert patched.status_code == 200
    assert patched.json()["face_shape"] == "Oval"

    # 3. Recommendations (>=2 distinct)
    rec = client.post(f"/api/recommendations/{session_id}", headers=h_alice, json={"count": 2})
    assert rec.status_code == 200, rec.text
    recs = rec.json()["recommendations"]
    assert len(recs) == 2
    assert recs[0]["hairstyle_id"] != recs[1]["hairstyle_id"]

    # 4. Async Virtual Try-On Generation (HTTP 202)
    gen = client.post(f"/api/generation/{session_id}", headers=h_alice, json={})
    assert gen.status_code == 202, gen.text
    assert len(gen.json()["job_ids"]) == 2

    # Poll until completed
    final_status = None
    for _ in range(40):
        st = client.get(f"/api/generation/{session_id}/status", headers=h_alice)
        assert st.status_code == 200
        final_status = st.json()
        if final_status["generation_status"] in ("COMPLETED", "PARTIALLY_COMPLETED", "FAILED"):
            break
        time.sleep(0.1)

    assert final_status is not None
    assert final_status["generation_status"] == "COMPLETED"
    assert final_status["completed_count"] == 2
    assert len(final_status["generated_images"]) == 2

    # 5. Results, Download, Favorites, History
    res = client.get(f"/api/results/{session_id}", headers=h_alice)
    assert res.status_code == 200
    res_data = res.json()
    assert res_data["completed_count"] == 2
    first_gen_img = res_data["results"][0]["generated_image"]
    assert first_gen_img["image_url"]

    dl = client.get(f"/api/results/images/{first_gen_img['id']}/download", headers=h_alice)
    assert dl.status_code == 200
    assert "attachment" in dl.headers.get("content-disposition", "")

    fav = client.post("/api/favorites", headers=h_alice, json={"generated_image_id": first_gen_img["id"]})
    assert fav.status_code == 201
    fav_id = fav.json()["id"]
    assert len(client.get("/api/favorites", headers=h_alice).json()) == 1
    assert client.delete(f"/api/favorites/{fav_id}", headers=h_bob).status_code == 403

    hist = client.get("/api/history", headers=h_alice)
    assert hist.status_code == 200
    assert hist.json()["stats"]["total_sessions"] == 1
    assert hist.json()["stats"]["total_generated_hairstyles"] == 2
    assert hist.json()["stats"]["total_saved_hairstyles"] == 1

    # 6. Custom virtual try-on
    custom = client.post(
        "/api/generation/custom",
        headers=h_alice,
        data={
            "session_id": session_id,
            "prompt": "Give me a modern low taper fade with a textured top.",
            "hairstyle_name": "Custom Taper Crop",
        },
    )
    assert custom.status_code == 202

    # 7. Delete session cleanly removes all assets
    assert client.delete(f"/api/history/{session_id}", headers=h_bob).status_code == 403
    del_resp = client.delete(f"/api/history/{session_id}", headers=h_alice)
    assert del_resp.status_code == 200
    assert client.get(f"/api/history/{session_id}", headers=h_alice).status_code == 404


@pytest.mark.skipif(not SAMPLE_PORTRAIT.exists(), reason="Sample portrait file not available")
def test_partial_generation_failure_and_independent_retry(client: TestClient, monkeypatch):
    """If 1 of 2 generations fails, session must be PARTIALLY_COMPLETED and retry must only rerun the failed style."""
    h_user = {"Authorization": _register_and_headers(client, "partial@example.com")["Authorization"]}

    up = client.post(
        "/api/images/upload",
        headers=h_user,
        files={"file": ("portrait.jpg", _portrait_bytes(), "image/jpeg")},
        data={"consent_confirmed": "true"},
    )
    sid = up.json()["session_id"]
    client.post(f"/api/analysis/{sid}", headers=h_user)
    recs = client.post(f"/api/recommendations/{sid}", headers=h_user, json={"count": 2}).json()["recommendations"]

    call_log = []
    original_generate_single = job_manager.generator.generate_single

    async def flaky_generate(req: TryOnGenerationRequest) -> TryOnGenerationOutput:
        call_log.append(req.recommendation_id)
        if req.recommendation_id == recs[1]["id"] and call_log.count(req.recommendation_id) == 1:
            return TryOnGenerationOutput(
                success=False,
                hairstyle_name=req.hairstyle_name,
                recommendation_id=req.recommendation_id,
                provider="mock",
                model_name="mock-demo-v1",
                is_mock=True,
                error_message="Simulated transient provider error",
            )
        return await original_generate_single(req)

    monkeypatch.setattr(job_manager.generator, "generate_single", flaky_generate)

    gen = client.post(f"/api/generation/{sid}", headers=h_user, json={})
    assert gen.status_code == 202

    st = None
    for _ in range(40):
        st = client.get(f"/api/generation/{sid}/status", headers=h_user).json()
        if st["generation_status"] in ("PARTIALLY_COMPLETED", "COMPLETED", "FAILED"):
            break
        time.sleep(0.1)

    assert st["generation_status"] == "PARTIALLY_COMPLETED"
    assert st["completed_count"] == 1
    assert st["failed_count"] == 1

    # Retry failed only — must NOT regenerate recs[0]
    retry = client.post(f"/api/generation/{sid}/retry", headers=h_user, json={})
    assert retry.status_code == 202
    assert len(retry.json()["job_ids"]) == 1

    for _ in range(40):
        st = client.get(f"/api/generation/{sid}/status", headers=h_user).json()
        if st["generation_status"] == "COMPLETED":
            break
        time.sleep(0.1)

    assert st["generation_status"] == "COMPLETED"
    assert st["completed_count"] == 2
    assert call_log.count(recs[0]["id"]) == 1  # Never regenerated!
    assert call_log.count(recs[1]["id"]) == 2  # Retried once!


def test_hairstyles_endpoints_and_health(client: TestClient):
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    r = client.get("/api/ready")
    assert r.status_code == 200
    assert r.json()["ready"] is True

    all_hs = client.get("/api/hairstyles")
    assert all_hs.status_code == 200
    assert all_hs.json()["total"] >= 50

    search = client.get("/api/hairstyles/search?q=Quiff")
    assert search.status_code == 200
    assert search.json()["total"] >= 2

    one = client.get("/api/hairstyles/HS001")
    assert one.status_code == 200
    assert one.json()["name"] == "Textured Crop"
