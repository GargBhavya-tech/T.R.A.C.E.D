from __future__ import annotations

from typing import TYPE_CHECKING, List, Optional
import numpy as np

if TYPE_CHECKING:

    from detection.tamper_signal_evaluator import TamperEvaluation

LABEL_TO_IDX: dict[str, int] = {
    "PHYSICAL_OCCLUSION": 0,
    "DEFOCUS": 1,
    "BRIGHTNESS_CHANGE": 2,
    "CONTRAST_CHANGE": 3,
    "EXPOSURE_GAMMA_CHANGE": 4,
    "FOV_ZOOM_CHANGE": 5,
}
IDX_TO_LABEL: dict[int, str] = {v: k for k, v in LABEL_TO_IDX.items()}

FEATURE_NAMES: List[str] = [
    "q0_edr_delta",
    "q1_edr_delta",
    "q2_edr_delta",
    "q3_edr_delta",
    "laplacian_delta_norm",
    "luminance_shift",
    "hist_bhattacharyya",
    "orb_match_ratio",
    "median_ikd_ratio",
    "brightness_dev",
    "contrast_dev",
    "saturation_dev",
    "layer2_sustained_norm",
    "fssm_sustained_norm",
    "fov_sustained_norm",
]

N_FEATURES = len(FEATURE_NAMES)

MAX_SUSTAINED_FRAMES: int = 300

def _safe(value, fallback: float = 0.0) -> float:

    if value is None:
        return fallback
    try:
        f = float(value)
        return f if np.isfinite(f) else fallback
    except (TypeError, ValueError):
        return fallback

def extract(evaluation: TamperEvaluation) -> np.ndarray:

    vec = np.zeros(N_FEATURES, dtype=np.float32)

    qedr = evaluation.quadrant_edr
    if qedr is not None and qedr.quadrant_drops is not None:
        for i, drop in enumerate(qedr.quadrant_drops[:4]):
            vec[i] = _safe(drop)

    _LAP_TYPICAL_MAX = 5000.0
    vec[4] = _safe(evaluation.laplacian_variance / _LAP_TYPICAL_MAX)

    if evaluation.fssm_label == "BRIGHTNESS_CHANGE":
        vec[5] = _safe(evaluation.settings_dev)
    else:
        vec[5] = 0.0

    hi = evaluation.histogram_intersection
    vec[6] = _safe(1.0 - hi if hi is not None else 0.0)

    fov = evaluation.fov_result
    if fov is not None and not fov.skipped:
        vec[7] = _safe(fov.match_ratio)
        vec[8] = _safe(fov.median_dist_ratio, fallback=1.0)
    else:
        vec[7] = 0.0
        vec[8] = 1.0

    dev = _safe(evaluation.settings_dev)
    label = evaluation.fssm_label or ""
    if label == "BRIGHTNESS_CHANGE":
        vec[9] = dev; vec[10] = 0.0; vec[11] = 0.0
    elif label == "CONTRAST_CHANGE":
        vec[9] = 0.0; vec[10] = dev; vec[11] = 0.0
    elif label == "EXPOSURE_GAMMA_CHANGE":
        vec[9] = 0.0; vec[10] = 0.0; vec[11] = dev
    else:
        vec[9] = dev; vec[10] = dev; vec[11] = dev

    vec[12] = 1.0 if evaluation.edr_triggered else 0.0
    vec[13] = 1.0 if evaluation.settings_triggered else 0.0
    fov_trig = (
        fov.sustained_frames / MAX_SUSTAINED_FRAMES
        if fov is not None and not fov.skipped
        else 0.0
    )
    vec[14] = _safe(min(fov_trig, 1.0))

    np.clip(vec, -1.0, 1.0, out=vec)
    return vec

def extract_batch(evaluations: list) -> np.ndarray:

    return np.stack([extract(e) for e in evaluations], axis=0)
