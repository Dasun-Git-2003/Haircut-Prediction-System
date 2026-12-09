"""MediaPipe Face Landmarker extraction, normalized facial geometry measurements, and head orientation."""
from __future__ import annotations

import logging
import math
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from app.config import settings
from app.services.face_detection import FaceBox

logger = logging.getLogger(__name__)

# Canonical MediaPipe Face Mesh (478-point) landmark indices
LM_FOREHEAD_TOP = 10
LM_CHIN_BOTTOM = 152
LM_FOREHEAD_LEFT = 54
LM_FOREHEAD_RIGHT = 284
LM_TEMPLE_LEFT = 127
LM_TEMPLE_RIGHT = 356
LM_CHEEK_LEFT = 234
LM_CHEEK_RIGHT = 454
LM_JAW_LEFT = 172
LM_JAW_RIGHT = 397
LM_CHIN_LEFT = 148
LM_CHIN_RIGHT = 377
LM_NOSE_TIP = 1
LM_LEFT_EYE_OUTER = 33
LM_RIGHT_EYE_OUTER = 263
LM_LEFT_EYE_INNER = 133
LM_RIGHT_EYE_INNER = 362
LM_MOUTH_LEFT = 61
LM_MOUTH_RIGHT = 291

# Key face oval indices for clean lightweight frontend landmark overlay
FACE_OVAL_INDICES = [
    10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288,
    397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136,
    172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109,
]

SYMMETRY_PAIRS = [
    (LM_FOREHEAD_LEFT, LM_FOREHEAD_RIGHT),
    (LM_CHEEK_LEFT, LM_CHEEK_RIGHT),
    (LM_JAW_LEFT, LM_JAW_RIGHT),
    (LM_CHIN_LEFT, LM_CHIN_RIGHT),
    (LM_LEFT_EYE_OUTER, LM_RIGHT_EYE_OUTER),
    (LM_LEFT_EYE_INNER, LM_RIGHT_EYE_INNER),
    (LM_MOUTH_LEFT, LM_MOUTH_RIGHT),
]


@dataclass
class HeadOrientation:
    yaw_deg: float
    pitch_deg: float
    roll_deg: float
    extreme_rotation: bool
    warning: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "yaw_deg": round(self.yaw_deg, 2),
            "pitch_deg": round(self.pitch_deg, 2),
            "roll_deg": round(self.roll_deg, 2),
            "extreme_rotation": self.extreme_rotation,
            "warning": self.warning,
        }


@dataclass
class FacialLandmarkAnalysis:
    is_valid: bool
    method: str  # "mediapipe_face_landmarker" or "bbox_heuristic_fallback"
    measurements: Dict[str, float] = field(default_factory=dict)
    head_orientation: Optional[HeadOrientation] = None
    overlay_landmarks: Dict[str, Any] = field(default_factory=dict)
    normalized_vector: List[float] = field(default_factory=list)
    uncertain: bool = False
    warnings: List[str] = field(default_factory=list)
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "is_valid": self.is_valid,
            "method": self.method,
            "measurements": self.measurements,
            "head_orientation": self.head_orientation.to_dict() if self.head_orientation else None,
            "overlay_landmarks": self.overlay_landmarks,
            "uncertain": self.uncertain,
            "warnings": self.warnings,
            "error_message": self.error_message,
        }


def _dist_2d(p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
    return math.hypot(p1[0] - p2[0], p1[1] - p2[1])


def _angle_deg(a: Tuple[float, float], vertex: Tuple[float, float], c: Tuple[float, float]) -> float:
    """Angle in degrees at `vertex` formed by rays vertex->a and vertex->c."""
    v1 = (a[0] - vertex[0], a[1] - vertex[1])
    v2 = (c[0] - vertex[0], c[1] - vertex[1])
    n1 = math.hypot(*v1)
    n2 = math.hypot(*v2)
    if n1 < 1e-6 or n2 < 1e-6:
        return 120.0
    cos_val = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)))
    return math.degrees(math.acos(cos_val))


def _euler_from_matrix(mat: np.ndarray) -> Tuple[float, float, float]:
    """Extract (pitch, yaw, roll) in degrees from a 4x4 MediaPipe facial transformation matrix."""
    r = mat[:3, :3]
    sy = math.sqrt(r[0, 0] * r[0, 0] + r[1, 0] * r[1, 0])
    singular = sy < 1e-6
    if not singular:
        pitch = math.atan2(r[2, 1], r[2, 2])
        yaw = math.atan2(-r[2, 0], sy)
        roll = math.atan2(r[1, 0], r[0, 0])
    else:
        pitch = math.atan2(-r[1, 2], r[1, 1])
        yaw = math.atan2(-r[2, 0], sy)
        roll = 0.0
    return math.degrees(pitch), math.degrees(yaw), math.degrees(roll)


class FacialLandmarkService:
    """Extracts 478 MediaPipe facial landmarks and computes resolution-invariant facial measurements."""

    def __init__(self, model_path: Optional[str] = None):
        self.model_path = self._resolve_model_path(model_path or settings.FACE_LANDMARKER_MODEL_PATH)

    @staticmethod
    def _resolve_model_path(configured: str) -> str:
        if os.path.isabs(configured) and os.path.exists(configured):
            return configured
        candidates = [
            configured,
            os.path.abspath(os.path.join(os.path.dirname(__file__), "../../ml/saved_models/face_landmarker.task")),
            os.path.abspath(os.path.join(os.getcwd(), "ml/saved_models/face_landmarker.task")),
        ]
        for path in candidates:
            if os.path.exists(path):
                return path
        return configured

    def extract(self, bgr_image: np.ndarray, face_box: Optional[FaceBox] = None) -> FacialLandmarkAnalysis:
        """Extract landmarks and measurements using MediaPipe Face Landmarker (with transparent fallback)."""
        if bgr_image is None or bgr_image.size == 0:
            return FacialLandmarkAnalysis(
                is_valid=False,
                method="none",
                error_message="Empty image provided for facial landmark extraction.",
            )

        if os.path.exists(self.model_path):
            try:
                return self._extract_mediapipe(bgr_image)
            except Exception as exc:
                logger.warning("MediaPipe FaceLandmarker failed, falling back to bbox estimation: %s", exc)

        return self._extract_fallback(bgr_image, face_box)

    def _extract_mediapipe(self, bgr_image: np.ndarray) -> FacialLandmarkAnalysis:
        import mediapipe as mp
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision as mp_vision

        h, w = bgr_image.shape[:2]
        rgb = cv2.cvtColor(bgr_image, cv2.COLOR_BGR2RGB)
        mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        options = mp_vision.FaceLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=self.model_path),
            output_face_blendshapes=False,
            output_facial_transformation_matrixes=True,
            num_faces=2,
            min_face_detection_confidence=0.45,
            min_face_presence_confidence=0.45,
        )
        with mp_vision.FaceLandmarker.create_from_options(options) as landmarker:
            result = landmarker.detect(mp_img)

        if not result.face_landmarks:
            return FacialLandmarkAnalysis(
                is_valid=False,
                method="mediapipe_face_landmarker",
                error_message="No facial landmarks detected. Ensure the face is clearly visible and front-facing.",
            )

        landmarks = result.face_landmarks[0]
        pts_px = [(lm.x * w, lm.y * h) for lm in landmarks]
        pts_norm = [(lm.x, lm.y) for lm in landmarks]

        # Key raw pixel distances (then normalized by cheekbone_width to eliminate resolution sensitivity)
        forehead_top = pts_px[LM_FOREHEAD_TOP]
        chin_bottom = pts_px[LM_CHIN_BOTTOM]
        forehead_l, forehead_r = pts_px[LM_FOREHEAD_LEFT], pts_px[LM_FOREHEAD_RIGHT]
        cheek_l, cheek_r = pts_px[LM_CHEEK_LEFT], pts_px[LM_CHEEK_RIGHT]
        jaw_l, jaw_r = pts_px[LM_JAW_LEFT], pts_px[LM_JAW_RIGHT]
        chin_l, chin_r = pts_px[LM_CHIN_LEFT], pts_px[LM_CHIN_RIGHT]
        eye_l, eye_r = pts_px[LM_LEFT_EYE_OUTER], pts_px[LM_RIGHT_EYE_OUTER]

        # Estimate true hairline height slightly above landmark 10 (MediaPipe #10 sits near upper forehead)
        brow_to_chin = _dist_2d(forehead_top, chin_bottom)
        face_length_px = brow_to_chin * 1.12
        forehead_width_px = _dist_2d(forehead_l, forehead_r)
        cheekbone_width_px = max(1.0, _dist_2d(cheek_l, cheek_r))
        jawline_width_px = _dist_2d(jaw_l, jaw_r)
        chin_width_px = _dist_2d(chin_l, chin_r)
        inter_ocular_px = max(1.0, _dist_2d(eye_l, eye_r))

        # Jaw angle at chin vertex (and lateral jaw angles averaged)
        chin_vertex_angle = _angle_deg(jaw_l, chin_bottom, jaw_r)
        left_jaw_angle = _angle_deg(cheek_l, jaw_l, chin_bottom)
        right_jaw_angle = _angle_deg(cheek_r, jaw_r, chin_bottom)
        jaw_angle_deg = (left_jaw_angle + right_jaw_angle) / 2.0

        # Resolution-invariant normalized ratios (relative to cheekbone width = 1.0)
        face_length_to_width = face_length_px / cheekbone_width_px
        forehead_to_cheekbone = forehead_width_px / cheekbone_width_px
        jaw_to_cheekbone = jawline_width_px / cheekbone_width_px
        chin_to_cheekbone = chin_width_px / cheekbone_width_px
        jaw_to_forehead = jawline_width_px / max(1.0, forehead_width_px)

        # Facial symmetry estimate across midline (nose tip + forehead-chin axis)
        mid_x = (pts_px[LM_FOREHEAD_TOP][0] + pts_px[LM_CHIN_BOTTOM][0] + pts_px[LM_NOSE_TIP][0]) / 3.0
        sym_errors: List[float] = []
        for idx_l, idx_r in SYMMETRY_PAIRS:
            dl = abs(mid_x - pts_px[idx_l][0])
            dr = abs(pts_px[idx_r][0] - mid_x)
            pair_span = max(1.0, dl + dr)
            sym_errors.append(abs(dl - dr) / pair_span)
        symmetry_score = max(0.0, min(1.0, 1.0 - float(np.mean(sym_errors)) * 2.0))

        # Head orientation from MediaPipe 4x4 transformation matrix (fallback to geometric eye/nose angles)
        if result.facial_transformation_matrixes:
            mat = np.array(result.facial_transformation_matrixes[0], dtype=np.float64)
            pitch_deg, yaw_deg, roll_deg = _euler_from_matrix(mat)
        else:
            roll_deg = math.degrees(math.atan2(eye_r[1] - eye_l[1], eye_r[0] - eye_l[0]))
            nose_x = pts_px[LM_NOSE_TIP][0]
            left_d = max(1.0, nose_x - cheek_l[0])
            right_d = max(1.0, cheek_r[0] - nose_x)
            yaw_deg = ((left_d - right_d) / (left_d + right_d)) * 45.0
            pitch_deg = 0.0

        extreme_rotation = abs(yaw_deg) > 25.0 or abs(pitch_deg) > 22.0 or abs(roll_deg) > 20.0
        warnings: List[str] = []
        rot_warning: Optional[str] = None
        if extreme_rotation:
            rot_warning = (
                f"Significant head tilt/turn detected (yaw {yaw_deg:.1f}°, pitch {pitch_deg:.1f}°, "
                f"roll {roll_deg:.1f}°). Face shape estimate may be less reliable."
            )
            warnings.append(rot_warning)

        orientation = HeadOrientation(
            yaw_deg=yaw_deg,
            pitch_deg=pitch_deg,
            roll_deg=roll_deg,
            extreme_rotation=extreme_rotation,
            warning=rot_warning,
        )

        measurements = {
            "face_length_estimate": round(face_length_to_width, 4),
            "forehead_width_estimate": round(forehead_to_cheekbone, 4),
            "cheekbone_width": 1.0,
            "jawline_width": round(jaw_to_cheekbone, 4),
            "chin_width": round(chin_to_cheekbone, 4),
            "jaw_angle": round(jaw_angle_deg, 2),
            "chin_angle": round(chin_vertex_angle, 2),
            "face_length_to_width_ratio": round(face_length_to_width, 4),
            "forehead_to_cheekbone_ratio": round(forehead_to_cheekbone, 4),
            "jaw_to_cheekbone_ratio": round(jaw_to_cheekbone, 4),
            "jaw_to_forehead_ratio": round(jaw_to_forehead, 4),
            "facial_symmetry_estimate": round(symmetry_score, 4),
            "inter_ocular_ratio": round(inter_ocular_px / cheekbone_width_px, 4),
        }

        overlay_landmarks = {
            "face_oval": [{"x": round(pts_norm[i][0], 4), "y": round(pts_norm[i][1], 4)} for i in FACE_OVAL_INDICES],
            "key_points": {
                "forehead_top": {"x": round(pts_norm[LM_FOREHEAD_TOP][0], 4), "y": round(pts_norm[LM_FOREHEAD_TOP][1], 4)},
                "chin_bottom": {"x": round(pts_norm[LM_CHIN_BOTTOM][0], 4), "y": round(pts_norm[LM_CHIN_BOTTOM][1], 4)},
                "forehead_left": {"x": round(pts_norm[LM_FOREHEAD_LEFT][0], 4), "y": round(pts_norm[LM_FOREHEAD_LEFT][1], 4)},
                "forehead_right": {"x": round(pts_norm[LM_FOREHEAD_RIGHT][0], 4), "y": round(pts_norm[LM_FOREHEAD_RIGHT][1], 4)},
                "cheek_left": {"x": round(pts_norm[LM_CHEEK_LEFT][0], 4), "y": round(pts_norm[LM_CHEEK_LEFT][1], 4)},
                "cheek_right": {"x": round(pts_norm[LM_CHEEK_RIGHT][0], 4), "y": round(pts_norm[LM_CHEEK_RIGHT][1], 4)},
                "jaw_left": {"x": round(pts_norm[LM_JAW_LEFT][0], 4), "y": round(pts_norm[LM_JAW_LEFT][1], 4)},
                "jaw_right": {"x": round(pts_norm[LM_JAW_RIGHT][0], 4), "y": round(pts_norm[LM_JAW_RIGHT][1], 4)},
                "nose_tip": {"x": round(pts_norm[LM_NOSE_TIP][0], 4), "y": round(pts_norm[LM_NOSE_TIP][1], 4)},
                "left_eye": {"x": round(pts_norm[LM_LEFT_EYE_OUTER][0], 4), "y": round(pts_norm[LM_LEFT_EYE_OUTER][1], 4)},
                "right_eye": {"x": round(pts_norm[LM_RIGHT_EYE_OUTER][0], 4), "y": round(pts_norm[LM_RIGHT_EYE_OUTER][1], 4)},
            },
            "measurement_axes": [
                {"label": "Face Length", "from": "forehead_top", "to": "chin_bottom"},
                {"label": "Forehead Width", "from": "forehead_left", "to": "forehead_right"},
                {"label": "Cheekbone Width", "from": "cheek_left", "to": "cheek_right"},
                {"label": "Jawline Width", "from": "jaw_left", "to": "jaw_right"},
            ],
        }

        feature_vector = [
            measurements["face_length_to_width_ratio"],
            measurements["forehead_to_cheekbone_ratio"],
            measurements["jaw_to_cheekbone_ratio"],
            measurements["chin_width"],
            measurements["jaw_to_forehead_ratio"],
            measurements["jaw_angle"] / 180.0,
            measurements["chin_angle"] / 180.0,
            measurements["facial_symmetry_estimate"],
        ]

        return FacialLandmarkAnalysis(
            is_valid=True,
            method="mediapipe_face_landmarker",
            measurements=measurements,
            head_orientation=orientation,
            overlay_landmarks=overlay_landmarks,
            normalized_vector=feature_vector,
            uncertain=extreme_rotation,
            warnings=warnings,
        )

    def _extract_fallback(self, bgr_image: np.ndarray, face_box: Optional[FaceBox]) -> FacialLandmarkAnalysis:
        """Transparent geometric fallback when MediaPipe model file is unavailable."""
        h, w = bgr_image.shape[:2]
        if face_box:
            fx, fy, fw, fh = face_box.x, face_box.y, face_box.width, face_box.height
        else:
            fw, fh = int(w * 0.45), int(h * 0.55)
            fx, fy = (w - fw) // 2, int(h * 0.18)

        ratio = round((fh * 1.1) / max(1.0, float(fw)), 4)
        measurements = {
            "face_length_estimate": ratio,
            "forehead_width_estimate": 0.88,
            "cheekbone_width": 1.0,
            "jawline_width": 0.80,
            "chin_width": 0.46,
            "jaw_angle": 132.0,
            "chin_angle": 115.0,
            "face_length_to_width_ratio": ratio,
            "forehead_to_cheekbone_ratio": 0.88,
            "jaw_to_cheekbone_ratio": 0.80,
            "jaw_to_forehead_ratio": 0.91,
            "facial_symmetry_estimate": 0.90,
            "inter_ocular_ratio": 0.62,
        }
        kp = {
            "forehead_top": {"x": round((fx + fw * 0.5) / w, 4), "y": round(fy / h, 4)},
            "chin_bottom": {"x": round((fx + fw * 0.5) / w, 4), "y": round((fy + fh) / h, 4)},
            "forehead_left": {"x": round((fx + fw * 0.12) / w, 4), "y": round((fy + fh * 0.22) / h, 4)},
            "forehead_right": {"x": round((fx + fw * 0.88) / w, 4), "y": round((fy + fh * 0.22) / h, 4)},
            "cheek_left": {"x": round((fx + fw * 0.04) / w, 4), "y": round((fy + fh * 0.5) / h, 4)},
            "cheek_right": {"x": round((fx + fw * 0.96) / w, 4), "y": round((fy + fh * 0.5) / h, 4)},
            "jaw_left": {"x": round((fx + fw * 0.14) / w, 4), "y": round((fy + fh * 0.78) / h, 4)},
            "jaw_right": {"x": round((fx + fw * 0.86) / w, 4), "y": round((fy + fh * 0.78) / h, 4)},
            "nose_tip": {"x": round((fx + fw * 0.5) / w, 4), "y": round((fy + fh * 0.55) / h, 4)},
            "left_eye": {"x": round((fx + fw * 0.28) / w, 4), "y": round((fy + fh * 0.38) / h, 4)},
            "right_eye": {"x": round((fx + fw * 0.72) / w, 4), "y": round((fy + fh * 0.38) / h, 4)},
        }
        return FacialLandmarkAnalysis(
            is_valid=True,
            method="bbox_heuristic_fallback",
            measurements=measurements,
            head_orientation=HeadOrientation(0.0, 0.0, 0.0, False),
            overlay_landmarks={
                "face_oval": [],
                "key_points": kp,
                "measurement_axes": [
                    {"label": "Face Length", "from": "forehead_top", "to": "chin_bottom"},
                    {"label": "Forehead Width", "from": "forehead_left", "to": "forehead_right"},
                    {"label": "Cheekbone Width", "from": "cheek_left", "to": "cheek_right"},
                    {"label": "Jawline Width", "from": "jaw_left", "to": "jaw_right"},
                ],
            },
            normalized_vector=[ratio, 0.88, 0.80, 0.46, 0.91, 132.0 / 180.0, 115.0 / 180.0, 0.90],
            uncertain=True,
            warnings=["MediaPipe Face Landmarker model unavailable; approximate geometric ratios used."],
        )
