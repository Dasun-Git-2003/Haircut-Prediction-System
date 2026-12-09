# StyleMorph AI — ML Training & AI Evaluation Methodology

## 1. Face Shape Classification Strategy

By default, StyleMorph AI uses `GeometryFaceShapeClassifier` (`backend/app/services/face_classifier.py`) built on normalized 478-point MediaPipe Face Landmarker ratios (`face_length_to_width_ratio`, `forehead_to_cheekbone_ratio`, `jaw_to_cheekbone_ratio`, `chin_width`, `jaw_angle`).

- **No Fabricated Confidence Scores:** Borderline measurements are surfaced honestly via `uncertain: true` and `alternative_shapes`, allowing users to override the estimate.
- **Styling Guideline Disclaimer:** Face shape classification is framed transparently as a 2D styling aid rather than a scientific determination.

## 2. Optional Custom ML Classifier Training (`backend/ml/training/train_face_shape_classifier.py`)

When a consenting or appropriately licensed labelled face shape dataset is available, organize images as:

```text
backend/ml/datasets/face_shapes/
├── Oval/
│   └── person001__front.jpg
├── Round/
├── Square/
├── Heart/
├── Diamond/
└── Oblong/
```

Run the training and model comparison pipeline:

```bash
cd backend
python ml/training/train_face_shape_classifier.py \
  --dataset-dir ml/datasets/face_shapes \
  --output-model ml/saved_models/face_shape_classifier.joblib
```

### Pipeline Stages
1. MediaPipe Face Landmarker feature extraction & filtering of extreme head-rotation outliers (`|yaw| > 25°`, `|pitch| > 22°`, `|roll| > 20°`).
2. `StandardScaler` feature normalization inside scikit-learn `Pipeline`s (preventing data leakage).
3. Group-aware splitting (`GroupShuffleSplit` & `GroupKFold`) keyed by `person_id` so the same person never appears in both train and test folds.
4. `GridSearchCV` hyperparameter tuning comparing:
   - Logistic Regression
   - Support Vector Machine (`SVC`)
   - Random Forest
   - XGBoost (when `xgboost` is installed)
   - Multilayer Perceptron (`MLPClassifier`)
5. Evaluation metrics recorded to `backend/ml/evaluation/training_report.json`: Accuracy, Macro Precision, Macro Recall, Macro F1-score, Confusion Matrix, and CV Macro F1.
6. The highest-Macro-F1 model is serialized via `joblib` and automatically loaded by `FaceClassifierService` on startup.

> **No Fabricated Metrics:** No synthetic dataset or invented benchmark metrics are included in this repository. Without a labelled dataset, the system cleanly retains the geometry-based classifier.

## 3. End-to-End Virtual Try-On Evaluation (`backend/ml/evaluation/evaluate_tryon.py`)

Run against a directory of consenting participant portraits:

```bash
cd backend
python ml/evaluation/evaluate_tryon.py --images-dir /path/to/consenting_portraits --ai-mode gemini
```

Produces:
- `evaluation_summary.json`: Face detection success rate, per-image batch duration, automated quality validation pass rates, background HSV similarity, and landmark geometry drift.
- `human_evaluation_rubric.csv`: Structured 1–5 human evaluation sheet covering identity preservation, hairstyle accuracy, image realism, and background preservation where automated metrics are insufficient.
