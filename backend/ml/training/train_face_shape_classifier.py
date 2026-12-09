"""
Custom ML Face Shape Classifier Training Pipeline (Section 29).

Compares Logistic Regression, Support Vector Machine, Random Forest, XGBoost, and
Multilayer Perceptron on normalized MediaPipe Face Landmarker features using
group-aware splitting, cross-validation, and hyperparameter tuning.

Does NOT fabricate datasets or evaluation metrics. If no labelled dataset is supplied,
retains the geometry-based classifier and prints dataset preparation instructions.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import cv2
import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import GridSearchCV, GroupKFold, GroupShuffleSplit, StratifiedKFold
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.svm import SVC

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services.face_classifier import VALID_FACE_SHAPES
from app.services.face_detection import FaceDetectionService
from app.services.facial_landmarks import FacialLandmarkService

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("stylemorph.ml.train")


def extract_dataset_features(dataset_dir: Path) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Walk `<dataset_dir>/<FaceShape>/*.{jpg,jpeg,png,webp}` and extract MediaPipe geometry vectors.
    Infers person/group ID from filename prefix before '__' if present, else image stem.
    """
    lm_service = FacialLandmarkService()
    detector = FaceDetectionService(landmarker_model_path=lm_service.model_path)

    features: List[List[float]] = []
    labels: List[str] = []
    groups: List[str] = []
    skipped = 0

    for shape in VALID_FACE_SHAPES:
        shape_dir = dataset_dir / shape
        if not shape_dir.exists():
            continue
        for img_path in sorted(shape_dir.glob("*")):
            if img_path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
                continue
            bgr = cv2.imread(str(img_path))
            if bgr is None:
                skipped += 1
                continue
            det = detector.detect(bgr)
            if not det.is_valid:
                skipped += 1
                continue
            lm = lm_service.extract(bgr, det.primary_box)
            if not lm.is_valid or not lm.normalized_vector:
                skipped += 1
                continue
            if lm.head_orientation and lm.head_orientation.extreme_rotation:
                skipped += 1
                continue

            features.append(lm.normalized_vector)
            labels.append(shape)
            person_group = img_path.stem.split("__")[0]
            groups.append(person_group)

    logger.info("Extracted %d valid facial feature samples (skipped %d).", len(features), skipped)
    return np.array(features, dtype=np.float32), np.array(labels), np.array(groups)


def build_candidate_models() -> Dict[str, Tuple[Pipeline, Dict[str, Any]]]:
    candidates: Dict[str, Tuple[Pipeline, Dict[str, Any]]] = {
        "LogisticRegression": (
            Pipeline([("scaler", StandardScaler()), ("clf", LogisticRegression(max_iter=1000, random_state=42))]),
            {"clf__C": [0.1, 1.0, 5.0]},
        ),
        "SVM": (
            Pipeline([("scaler", StandardScaler()), ("clf", SVC(probability=True, random_state=42))]),
            {"clf__C": [0.5, 1.0, 5.0], "clf__kernel": ["rbf", "linear"]},
        ),
        "RandomForest": (
            Pipeline([("scaler", StandardScaler()), ("clf", RandomForestClassifier(random_state=42))]),
            {"clf__n_estimators": [100, 200], "clf__max_depth": [None, 10, 20]},
        ),
        "MLP": (
            Pipeline([("scaler", StandardScaler()), ("clf", MLPClassifier(max_iter=600, random_state=42))]),
            {"clf__hidden_layer_sizes": [(64,), (64, 32)], "clf__alpha": [0.001, 0.01]},
        ),
    }
    try:
        from xgboost import XGBClassifier

        candidates["XGBoost"] = (
            Pipeline(
                [
                    ("scaler", StandardScaler()),
                    ("clf", XGBClassifier(eval_metric="mlogloss", random_state=42)),
                ]
            ),
            {"clf__n_estimators": [100, 200], "clf__max_depth": [3, 5]},
        )
    except ImportError:
        logger.info("xgboost not installed; skipping XGBoost candidate (install xgboost to include it).")

    return candidates


def train_and_evaluate(dataset_dir: Path, output_model: Path, report_path: Path) -> None:
    if not dataset_dir.exists():
        logger.warning(
            "No labelled dataset found at %s. Retaining geometry-based classifier.\n"
            "To train a custom ML model, organize consenting/licensed portrait images as:\n"
            "  %s/{Oval,Round,Square,Heart,Diamond,Oblong}/<person_id>__<img_id>.jpg",
            dataset_dir,
            dataset_dir,
        )
        return

    X, y_raw, groups = extract_dataset_features(dataset_dir)
    if len(X) < 30 or len(set(y_raw)) < 2:
        logger.warning(
            "Insufficient labelled samples (%d samples across %d classes). "
            "At least 30 valid samples across >=2 face shape classes are required. Retaining geometry classifier.",
            len(X),
            len(set(y_raw)),
        )
        return

    encoder = LabelEncoder()
    y = encoder.fit_transform(y_raw)
    classes = list(encoder.classes_)

    # Group-aware train/test split to prevent person leakage across splits
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
    train_idx, test_idx = next(splitter.split(X, y, groups=groups))
    X_train, X_test = X[train_idx], X[test_idx]
    y_train, y_test = y[train_idx], y[test_idx]
    g_train = groups[train_idx]

    unique_train_groups = len(set(g_train))
    cv = GroupKFold(n_splits=min(5, unique_train_groups)) if unique_train_groups >= 3 else StratifiedKFold(n_splits=3)

    results: Dict[str, Any] = {}
    best_name = ""
    best_f1 = -1.0
    best_estimator = None

    for name, (pipe, param_grid) in build_candidate_models().items():
        logger.info("Tuning %s...", name)
        search = GridSearchCV(pipe, param_grid=param_grid, scoring="f1_macro", cv=cv, n_jobs=-1)
        if isinstance(cv, GroupKFold):
            search.fit(X_train, y_train, groups=g_train)
        else:
            search.fit(X_train, y_train)

        preds = search.best_estimator_.predict(X_test)
        acc = float(accuracy_score(y_test, preds))
        prec = float(precision_score(y_test, preds, average="macro", zero_division=0))
        rec = float(recall_score(y_test, preds, average="macro", zero_division=0))
        macro_f1 = float(f1_score(y_test, preds, average="macro", zero_division=0))
        cm = confusion_matrix(y_test, preds).tolist()

        results[name] = {
            "best_params": search.best_params_,
            "cv_macro_f1": round(float(search.best_score_), 4),
            "test_accuracy": round(acc, 4),
            "test_macro_precision": round(prec, 4),
            "test_macro_recall": round(rec, 4),
            "test_macro_f1": round(macro_f1, 4),
            "confusion_matrix": cm,
        }
        logger.info("%s -> CV Macro F1: %.4f | Test Macro F1: %.4f | Test Acc: %.4f", name, search.best_score_, macro_f1, acc)

        if macro_f1 > best_f1:
            best_f1 = macro_f1
            best_name = name
            best_estimator = search.best_estimator_

    if best_estimator is not None:
        output_model.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {
                "model": best_estimator,
                "classes": classes,
                "best_model_name": best_name,
                "metrics": results[best_name],
            },
            output_model,
        )
        logger.info("Saved best validated model (%s) to %s", best_name, output_model)

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps({"classes": classes, "sample_count": int(len(X)), "models": results, "best_model": best_name}, indent=2),
        encoding="utf-8",
    )
    logger.info("Wrote evaluation report to %s", report_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train StyleMorph AI custom face shape classifier.")
    parser.add_argument("--dataset-dir", type=Path, default=BACKEND_ROOT / "ml" / "datasets" / "face_shapes")
    parser.add_argument("--output-model", type=Path, default=BACKEND_ROOT / "ml" / "saved_models" / "face_shape_classifier.joblib")
    parser.add_argument("--report", type=Path, default=BACKEND_ROOT / "ml" / "evaluation" / "training_report.json")
    args = parser.parse_args()
    train_and_evaluate(args.dataset_dir, args.output_model, args.report)
