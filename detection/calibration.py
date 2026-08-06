from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

import cv2
import numpy as np

from detection.edr import compute_edr

HIST_BINS = 256
ORB_FEATURES = 500

KEYPOINT_FLOOR = 15

@dataclass
class QuadrantStats:
    brightness_mean: float
    contrast_std: float
    hist: np.ndarray
    edge_density: float
    keypoints: list
    descriptors: Optional[np.ndarray]
    keypoint_count_usable: bool

    def keypoint_coords(self) -> List[Tuple[float, float]]:

        return [kp.pt for kp in self.keypoints]

@dataclass
class CalibrationSnapshot:
    whole_frame: QuadrantStats
    quadrants: List[QuadrantStats]
    n_quadrants: int
    frame_shape: Tuple[int, int]

def _quadrant_boxes(height: int, width: int, n_quadrants: int) -> List[Tuple[int, int, int, int]]:

    if n_quadrants == 4:
        rows, cols = 2, 2
    elif n_quadrants == 8:
        rows, cols = 2, 4
    else:
        raise ValueError(
            f"n_quadrants={n_quadrants} not supported (use 4 or 8). "
            "See bible §11.3: only move to 8 if real test clips show it matters."
        )

    boxes = []
    row_h = height // rows
    col_w = width // cols
    for r in range(rows):
        for c in range(cols):
            y0 = r * row_h
            y1 = (r + 1) * row_h if r < rows - 1 else height
            x0 = c * col_w
            x1 = (c + 1) * col_w if c < cols - 1 else width
            boxes.append((y0, y1, x0, x1))
    return boxes

def _compute_stats(
    gray_crop: np.ndarray,
    offset_xy: Tuple[int, int],
    orb: cv2.ORB,
) -> QuadrantStats:

    brightness_mean = float(gray_crop.mean())
    contrast_std = float(gray_crop.std())

    hist = cv2.calcHist([gray_crop], [0], None, [HIST_BINS], [0, 256]).flatten()
    hist_sum = hist.sum()
    hist = hist / hist_sum if hist_sum > 0 else hist

    edge_density = compute_edr(gray_crop)

    raw_kps, descriptors = orb.detectAndCompute(gray_crop, None)
    if raw_kps is None:
        raw_kps = []

    ox, oy = offset_xy
    translated_kps = []
    for kp in raw_kps:
        translated_kps.append(cv2.KeyPoint(
            x=kp.pt[0] + ox,
            y=kp.pt[1] + oy,
            size=kp.size,
            angle=kp.angle,
            response=kp.response,
            octave=kp.octave,
            class_id=kp.class_id,
        ))

    usable = len(translated_kps) >= KEYPOINT_FLOOR

    return QuadrantStats(
        brightness_mean=brightness_mean,
        contrast_std=contrast_std,
        hist=hist,
        edge_density=edge_density,
        keypoints=translated_kps,
        descriptors=descriptors,
        keypoint_count_usable=usable,
    )

def compute_calibration(
    frame_bgr: np.ndarray,
    n_quadrants: int = 4,
) -> CalibrationSnapshot:

    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY) if frame_bgr.ndim == 3 else frame_bgr
    height, width = gray.shape[:2]

    orb = cv2.ORB_create(nfeatures=ORB_FEATURES)

    whole_frame = _compute_stats(gray, offset_xy=(0, 0), orb=orb)

    quadrants = []
    for (y0, y1, x0, x1) in _quadrant_boxes(height, width, n_quadrants):
        crop = gray[y0:y1, x0:x1]
        quadrants.append(_compute_stats(crop, offset_xy=(x0, y0), orb=orb))

    return CalibrationSnapshot(
        whole_frame=whole_frame,
        quadrants=quadrants,
        n_quadrants=n_quadrants,
        frame_shape=(height, width),
    )
