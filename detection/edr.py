from dataclasses import dataclass

import cv2
import numpy as np

DEFAULT_GRADIENT_THRESHOLD = 50.0

@dataclass
class EDRResult:
    node_id: str
    frame_index: int
    edr: float

class EDRSignal:

    def __init__(self, node_id: str, gradient_threshold: float = DEFAULT_GRADIENT_THRESHOLD):
        self.node_id = node_id
        self.gradient_threshold = gradient_threshold
        self._frame_index = 0

    def compute(self, image: np.ndarray) -> EDRResult:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
        gray = gray.astype(np.float64)

        gx = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
        gy = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
        magnitude = cv2.magnitude(gx, gy)

        edge_pixel_count = int(np.count_nonzero(magnitude > self.gradient_threshold))
        edr = edge_pixel_count / magnitude.size

        result = EDRResult(node_id=self.node_id, frame_index=self._frame_index, edr=edr)
        self._frame_index += 1
        return result

def compute_edr(image: np.ndarray, gradient_threshold: float = DEFAULT_GRADIENT_THRESHOLD) -> float:

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    gray = gray.astype(np.float64)
    gx = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
    magnitude = cv2.magnitude(gx, gy)
    return float(np.count_nonzero(magnitude > gradient_threshold)) / magnitude.size
