from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np

N_BINS = 32

@dataclass
class HistogramResult:
    node_id: str
    frame_index: int
    intersection: Optional[float]

def _intensity_histogram(image: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    hist = cv2.calcHist([gray], [0], None, [N_BINS], [0, 256])

    cv2.normalize(hist, hist, alpha=1, norm_type=cv2.NORM_L1)
    return hist

class HistogramSignal:

    def __init__(self, node_id: str):
        self.node_id = node_id
        self._frame_index = 0
        self._prev_hist: Optional[np.ndarray] = None

    def compute(self, image: np.ndarray) -> HistogramResult:
        hist = _intensity_histogram(image)

        if self._prev_hist is None:
            intersection = None
        else:
            intersection = float(cv2.compareHist(self._prev_hist, hist, cv2.HISTCMP_INTERSECT))

        result = HistogramResult(node_id=self.node_id, frame_index=self._frame_index, intersection=intersection)
        self._prev_hist = hist
        self._frame_index += 1
        return result
