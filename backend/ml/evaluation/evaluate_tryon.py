"""Reproducible AI evaluation script for StyleMorph AI (Section 30 — AI Evaluation)."""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import Settings
from app.services.face_classifier import FaceClassifierService
from app.services.face_detection import FaceDetectionService
from app.services.facial_landmarks import FacialLandmarkService
from app.services.hair_analysis import HairAnalysisService
from app.services.image_generator import ImageGeneratorService
from app.services.image_preprocessing import validate_and_preprocess_image
from app.services.quality_validator import QualityValidatorService
from app.services.recommendation_engine import RecommendationEngine


async def evaluate_directory(images_dir: Path, out_dir: Path, ai_mode: str = "mock") -> None:
    if not images_dir.exists():
        print(f"No evaluation image folder found at {images_dir}. Provide consenting test portraits to run evaluation.")
        return

    out_dir.mkdir(parents=True, exist_ok=True)
    app_settings = Settings(AI_MODE=ai_mode, IMAGE_GENERATION_PROVIDER="gemini" if ai_mode == "gemini" else "mock")
    lm_svc = FacialLandmarkService()
    detector = FaceDetectionService(landmarker_model_path=lm_svc.model_path)
    clf = FaceClassifierService()
    hair_svc = HairAnalysisService(app_settings=app_settings)
    rec_engine = RecommendationEngine(app_settings=app_settings)
    gen_svc = ImageGeneratorService(app_settings=app_settings)
    validator = QualityValidatorService(face_detector=detector, landmark_service=lm_svc)

    image_paths = [p for p in sorted(images_dir.glob("*")) if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}]
    if not image_paths:
        print(f"No images found in {images_dir}.")
        return

    records: List[Dict[str, Any]] = []
    rubric_rows: List[Dict[str, Any]] = []

    for img_path in image_paths:
        raw = img_path.read_bytes()
        bundle = validate_and_preprocess_image(raw, enforce_quality_gates=False)
        det = detector.detect(bundle.cv_bgr_image)
        if not det.is_valid:
            records.append({"image": img_path.name, "face_detected": False, "error": det.error_message})
            continue

        lm = lm_svc.extract(bundle.cv_bgr_image, det.primary_box)
        face = clf.classify(lm.measurements, lm.normalized_vector, lm.uncertain)
        hair = await hair_svc.analyze(bundle.ai_ready_bytes, bundle.mime_type, bundle.cv_bgr_image)
        recs = await rec_engine.recommend(
            face_analysis={"face_shape": face.face_shape, "measurements": lm.measurements},
            hair_analysis=hair,
            user_preferences={},
            image_bytes=bundle.ai_ready_bytes,
            count=2,
        )

        t0 = time.perf_counter()
        outputs = await gen_svc.generate_batch_from_original(
            original_image_bytes=bundle.original_reference_bytes,
            original_mime_type=bundle.mime_type,
            items=recs["recommendations"][:2],
        )
        batch_dur = round(time.perf_counter() - t0, 3)

        gen_metrics = []
        for idx, out in enumerate(outputs, 1):
            val = validator.validate(bundle.original_reference_bytes, out.image_bytes, is_mock=out.is_mock) if out.success and out.image_bytes else None
            gen_metrics.append(
                {
                    "hairstyle": out.hairstyle_name,
                    "success": out.success,
                    "duration_s": out.duration_seconds,
                    "valid": val.is_valid if val else False,
                    "bg_similarity": val.metrics.get("background_similarity") if val else None,
                    "lw_delta": val.metrics.get("landmark_lw_ratio_delta") if val else None,
                }
            )
            rubric_rows.append(
                {
                    "image": img_path.name,
                    "hairstyle_name": out.hairstyle_name,
                    "ai_mode": ai_mode,
                    "auto_success": out.success,
                    "human_identity_preservation_1_to_5": "",
                    "human_hairstyle_accuracy_1_to_5": "",
                    "human_image_realism_1_to_5": "",
                    "human_background_preservation_1_to_5": "",
                    "reviewer_notes": "",
                }
            )

        records.append(
            {
                "image": img_path.name,
                "face_detected": True,
                "estimated_face_shape": face.face_shape,
                "batch_duration_s": batch_dur,
                "generations": gen_metrics,
            }
        )

    summary = {
        "ai_mode": ai_mode,
        "images_evaluated": len(image_paths),
        "face_detection_success_rate": round(sum(1 for r in records if r.get("face_detected")) / len(image_paths), 4),
        "records": records,
    }
    (out_dir / "evaluation_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    with open(out_dir / "human_evaluation_rubric.csv", "w", newline="", encoding="utf-8") as fh:
        if rubric_rows:
            writer = csv.DictWriter(fh, fieldnames=list(rubric_rows[0].keys()))
            writer.writeheader()
            writer.writerows(rubric_rows)

    print(f"Evaluation complete. Saved reports to {out_dir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate StyleMorph AI end-to-end pipeline.")
    parser.add_argument("--images-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, default=BACKEND_ROOT / "ml" / "evaluation" / "results")
    parser.add_argument("--ai-mode", choices=["mock", "gemini"], default="mock")
    args = parser.parse_args()
    asyncio.run(evaluate_directory(args.images_dir, args.out_dir, args.ai_mode))
