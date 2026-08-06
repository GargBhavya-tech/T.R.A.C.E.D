from dataclasses import dataclass

import cv2
import numpy as np

@dataclass
class LaplacianResult:
    node_id: str
    frame_index: int
    variance: float

class LaplacianSignal:

    def __init__(self, node_id: str):
        self.node_id = node_id
        self._frame_index = 0

    def compute(self, image: np.ndarray) -> LaplacianResult:
        variance = compute_laplacian_variance(image)
        result = LaplacianResult(node_id=self.node_id, frame_index=self._frame_index, variance=variance)
        self._frame_index += 1
        return result

def compute_laplacian_variance(image: np.ndarray) -> float:

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    laplacian = cv2.Laplacian(gray, cv2.CV_64F)
    return float(laplacian.var())
