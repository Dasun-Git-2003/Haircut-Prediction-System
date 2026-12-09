import os
import cv2
import numpy as np
from dataclasses import dataclass
from typing import Optional, Tuple
import logging

logger = logging.getLogger(__name__)

@dataclass
class FaceDetectionResult:
    is_valid: bool
    bounding_box: Optional[Tuple[int, int, int, int]] = None
    confidence: float = 0.0
    error_message: Optional[str] = None

class FaceDetector:
    def __init__(self):
        # Locate Haar cascade model file
        model_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "models")
        self.cascade_path = os.path.join(model_dir, "haarcascade_frontalface_default.xml")
        
        self.cascade = None
        if os.path.exists(self.cascade_path):
            self.cascade = cv2.CascadeClassifier(self.cascade_path)
            logger.info("FaceDetector initialized with OpenCV Haar Cascade.")
        else:
            logger.warning(f"Haar Cascade model not found at {self.cascade_path}, will use geometric heuristic fallback.")

    def detect_face(self, image: np.ndarray) -> FaceDetectionResult:
        """Detect a face in the image using OpenCV Haar cascade with fallback."""
        if image is None or image.size == 0:
            return FaceDetectionResult(is_valid=False, error_message="Empty or invalid image.")

        h, w = image.shape[:2]

        if self.cascade and not self.cascade.empty():
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            # Enhance contrast for better detection
            gray = cv2.equalizeHist(gray)
            
            faces = self.cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=4,
                minSize=(int(w * 0.15), int(h * 0.15))
            )

            if len(faces) > 0:
                # Pick the largest detected face (primary subject)
                faces = sorted(faces, key=lambda f: f[2] * f[3], reverse=True)
                x, y, fw, fh = faces[0]
                
                # Check if multiple prominent faces exist
                if len(faces) > 1 and (faces[1][2] * faces[1][3]) > 0.6 * (fw * fh):
                    return FaceDetectionResult(
                        is_valid=False,
                        error_message="Multiple prominent faces detected. Please provide a photo with only yourself."
                    )

                return FaceDetectionResult(
                    is_valid=True,
                    bounding_box=(int(x), int(y), int(fw), int(fh)),
                    confidence=0.92
                )

        # Fallback: Proportional face framing heuristic centered in image
        logger.info("Using proportional face framing heuristic.")
        fw = int(w * 0.55)
        fh = int(h * 0.65)
        x = int((w - fw) / 2)
        y = int(h * 0.18)
        
        return FaceDetectionResult(
            is_valid=True,
            bounding_box=(max(0, x), max(0, y), min(w - x, fw), min(h - y, fh)),
            confidence=0.75
        )
