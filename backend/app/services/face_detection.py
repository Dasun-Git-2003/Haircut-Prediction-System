"""Face detection service ensuring exactly one clear face is present."""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from typing import List, Optional, Tuple

import cv2
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class FaceBox:
    x: int
    y: int
    width: int
    height: int

    def to_dict(self) -> dict:
        return {"x": self.x, "y": self.y, "width": self.width, "height": self.height}


@dataclass
class FaceDetectionResult:
    is_valid: bool
    face_count: int
    primary_box: Optional[FaceBox] = None
    all_boxes: List[FaceBox] = None  # type: ignore[assignment]
    detector_used: str = "mediapipe"
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    guidance: Optional[str] = None

    def __post_init__(self):
        if self.all_boxes is None:
            self.all_boxes = []


class FaceDetectionService:
    """
    Detects faces in an image and enforces the single-person requirement:
    - Rejects photographs with no detectable face.
    - Rejects photographs containing multiple faces.
    """

    def __init__(self, landmarker_model_path: Optional[str] = None):
        self.landmarker_model_path = landmarker_model_path
        self._cascade = self._load_haar_cascade()

    @staticmethod
    def _load_haar_cascade() -> Optional[cv2.CascadeClassifier]:
        candidates = [
            os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml"),
            os.path.abspath(
                os.path.join(os.path.dirname(__file__), "../ml/models/haarcascade_frontalface_default.xml")
            ),
        ]
        for path in candidates:
            if path and os.path.exists(path):
                clf = cv2.CascadeClassifier(path)
                if not clf.empty():
                    return clf
        return None

    def _detect_with_mediapipe(self, bgr_image: np.ndarray) -> Optional[List[FaceBox]]:
        """Use MediaPipe FaceLandmarker with num_faces=5 to accurately count faces."""
        if not self.landmarker_model_path or not os.path.exists(self.landmarker_model_path):
            return None
        try:
            import mediapipe as mp
            from mediapipe.tasks import python as mp_python
            from mediapipe.tasks.python import vision as mp_vision

            h, w = bgr_image.shape[:2]
            rgb = cv2.cvtColor(bgr_image, cv2.COLOR_BGR2RGB)
            mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            options = mp_vision.FaceLandmarkerOptions(
                base_options=mp_python.BaseOptions(model_asset_path=self.landmarker_model_path),
                num_faces=5,
                min_face_detection_confidence=0.45,
                min_face_presence_confidence=0.45,
            )
            with mp_vision.FaceLandmarker.create_from_options(options) as detector:
                result = detector.detect(mp_img)

            boxes: List[FaceBox] = []
            for lm_list in result.face_landmarks or []:
                xs = [lm.x * w for lm in lm_list]
                ys = [lm.y * h for lm in lm_list]
                x1, x2 = max(0, int(min(xs))), min(w, int(max(xs)))
                y1, y2 = max(0, int(min(ys))), min(h, int(max(ys)))
                if (x2 - x1) > 10 and (y2 - y1) > 10:
                    boxes.append(FaceBox(x=x1, y=y1, width=x2 - x1, height=y2 - y1))
            return boxes
        except Exception as exc:
            logger.warning("MediaPipe face detection unavailable, falling back to Haar: %s", exc)
            return None

    def _detect_with_haar(self, bgr_image: np.ndarray) -> List[FaceBox]:
        if self._cascade is None:
            return []
        h, w = bgr_image.shape[:2]
        gray = cv2.cvtColor(bgr_image, cv2.COLOR_BGR2GRAY)
        gray = cv2.equalizeHist(gray)
        min_dim = max(36, int(min(h, w) * 0.12))
        raw_faces = self._cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(min_dim, min_dim),
        )
        boxes = [FaceBox(x=int(x), y=int(y), width=int(fw), height=int(fh)) for (x, y, fw, fh) in raw_faces]
        return self._non_max_suppress(boxes)

    @staticmethod
    def _non_max_suppress(boxes: List[FaceBox], iou_threshold: float = 0.35) -> List[FaceBox]:
        if len(boxes) <= 1:
            return boxes
        ordered = sorted(boxes, key=lambda b: b.width * b.height, reverse=True)
        kept: List[FaceBox] = []
        for candidate in ordered:
            overlap = False
            for existing in kept:
                ix1 = max(candidate.x, existing.x)
                iy1 = max(candidate.y, existing.y)
                ix2 = min(candidate.x + candidate.width, existing.x + existing.width)
                iy2 = min(candidate.y + candidate.height, existing.y + existing.height)
                inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
                area_c = candidate.width * candidate.height
                area_e = existing.width * existing.height
                union = max(1, area_c + area_e - inter)
                if inter / union > iou_threshold:
                    overlap = True
                    break
            if not overlap:
                kept.append(candidate)
        return kept

    def detect(self, bgr_image: np.ndarray) -> FaceDetectionResult:
        """Detect faces and enforce single-face rule."""
        if bgr_image is None or bgr_image.size == 0:
            return FaceDetectionResult(
                is_valid=False,
                face_count=0,
                error_code="EMPTY_IMAGE",
                error_message="Cannot detect faces in an empty image.",
            )

        detector_used = "mediapipe"
        boxes = self._detect_with_mediapipe(bgr_image)
        if boxes is None:
            detector_used = "opencv_haar"
            boxes = self._detect_with_haar(bgr_image)
        elif len(boxes) == 0:
            # Double check with Haar in case of subtle lighting
            haar_boxes = self._detect_with_haar(bgr_image)
            if haar_boxes:
                boxes = haar_boxes
                detector_used = "opencv_haar"

        boxes = sorted(boxes, key=lambda b: b.width * b.height, reverse=True)

        if len(boxes) == 0:
            return FaceDetectionResult(
                is_valid=False,
                face_count=0,
                detector_used=detector_used,
                error_code="NO_FACE_DETECTED",
                error_message="No face was detected in the uploaded photograph.",
                guidance=(
                    "Please upload a clear, front-facing portrait photo where your entire face and head "
                    "are clearly visible without heavy shadows, sunglasses, or obstructions."
                ),
            )

        # Filter tiny spurious detections (< 15% of primary face area)
        primary_area = boxes[0].width * boxes[0].height
        significant_faces = [b for b in boxes if (b.width * b.height) >= 0.15 * primary_area]

        if len(significant_faces) > 1:
            return FaceDetectionResult(
                is_valid=False,
                face_count=len(significant_faces),
                primary_box=significant_faces[0],
                all_boxes=significant_faces,
                detector_used=detector_used,
                error_code="MULTIPLE_FACES_DETECTED",
                error_message=f"{len(significant_faces)} faces detected. Please upload a photo containing only one person.",
                guidance="Crop the photograph or upload a solo portrait so only one person appears in the frame.",
            )

        h, w = bgr_image.shape[:2]
        primary = significant_faces[0]
        face_area_ratio = (primary.width * primary.height) / float(max(1, w * h))
        if face_area_ratio < 0.025:
            return FaceDetectionResult(
                is_valid=False,
                face_count=1,
                primary_box=primary,
                all_boxes=significant_faces,
                detector_used=detector_used,
                error_code="FACE_TOO_SMALL",
                error_message="The detected face is too small in the frame for accurate analysis.",
                guidance="Move closer to the camera or crop the portrait so your head and shoulders fill most of the frame.",
            )

        return FaceDetectionResult(
            is_valid=True,
            face_count=1,
            primary_box=primary,
            all_boxes=significant_faces,
            detector_used=detector_used,
        )
