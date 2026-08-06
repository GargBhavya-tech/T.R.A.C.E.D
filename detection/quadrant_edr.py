from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

import cv2
import numpy as np

from detection.calibration import CalibrationSnapshot, _quadrant_boxes
from detection.edr import DEFAULT_GRADIENT_THRESHOLD

MIN_CALIBRATED_EDR_WEIGHT = 0.01

@dataclass
class QuadrantEDRResult:
    node_id: str
    frame_index: int

    live_edrs: List[float]

    quadrant_drops: List[float]

    weighted_drop: float

    max_drop: float
    min_drop: float

    weights: List[float]

    has_usable_quadrants: bool

class QuadrantEDRSignal:

    def __init__(self, node_id: str, calibration: CalibrationSnapshot,
                 gradient_threshold: float = DEFAULT_GRADIENT_THRESHOLD):
        self.node_id = node_id
        self.gradient_threshold = gradient_threshold
        self._frame_index = 0
        self._update_calibration(calibration)

    def _update_calibration(self, calibration: CalibrationSnapshot) -> None:
        self._calibration = calibration
        self._baseline_edrs: List[float] = [
            q.edge_density for q in calibration.quadrants
        ]
        self._weights: List[float] = self._compute_weights(self._baseline_edrs)

    @staticmethod
    def _compute_weights(baseline_edrs: List[float]) -> List[float]:

        raw = [max(e, 0.0) for e in baseline_edrs]
        floored = [e if e >= MIN_CALIBRATED_EDR_WEIGHT else 0.0 for e in raw]
        total = sum(floored)
        if total == 0.0:

            n = len(baseline_edrs)
            return [1.0 / n] * n
        return [e / total for e in floored]

    def recalibrate(self, calibration: CalibrationSnapshot) -> None:

        self._update_calibration(calibration)

    @staticmethod
    def _compute_quadrant_edr(
        gray: np.ndarray,
        calibration: CalibrationSnapshot,
        gradient_threshold: float,
    ) -> List[float]:

        h, w = gray.shape[:2]
        boxes = _quadrant_boxes(h, w, calibration.n_quadrants)
        live_edrs = []
        for y0, y1, x0, x1 in boxes:
            crop = gray[y0:y1, x0:x1].astype(np.float64)
            gx = cv2.Sobel(crop, cv2.CV_64F, 1, 0, ksize=3)
            gy = cv2.Sobel(crop, cv2.CV_64F, 0, 1, ksize=3)
            mag = cv2.magnitude(gx, gy)
            edr = float(np.count_nonzero(mag > gradient_threshold)) / mag.size
            live_edrs.append(edr)
        return live_edrs

    def compute(self, frame_bgr: np.ndarray) -> QuadrantEDRResult:

        gray = (
            cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
            if frame_bgr.ndim == 3 else frame_bgr
        )

        live_edrs = self._compute_quadrant_edr(
            gray, self._calibration, self.gradient_threshold
        )

        drops = [
            (base - live) / max(base, MIN_CALIBRATED_EDR_WEIGHT)
            for base, live in zip(self._baseline_edrs, live_edrs)
        ]

        weighted = sum(w * d for w, d in zip(self._weights, drops))

        max_drop = max(drops) if drops else 0.0
        min_drop = min(drops) if drops else 0.0

        has_usable = any(
            b >= MIN_CALIBRATED_EDR_WEIGHT for b in self._baseline_edrs
        )

        result = QuadrantEDRResult(
            node_id=self.node_id,
            frame_index=self._frame_index,
            live_edrs=live_edrs,
            quadrant_drops=drops,
            weighted_drop=weighted,
            max_drop=max_drop,
            min_drop=min_drop,
            weights=list(self._weights),
            has_usable_quadrants=has_usable,
        )
        self._frame_index += 1
        return result
