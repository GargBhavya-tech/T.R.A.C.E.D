from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Optional

import cv2
import numpy as np

from detection.edr import EDRSignal
from detection.histogram import _intensity_histogram

NORMAL = "NORMAL"
BRIGHTNESS_CHANGE = "BRIGHTNESS_CHANGE"
CONTRAST_CHANGE = "CONTRAST_CHANGE"
EXPOSURE_GAMMA_CHANGE = "EXPOSURE_GAMMA_CHANGE"
FOV_ZOOM_CHANGE = "FOV_ZOOM_CHANGE"
UNKNOWN_DEVIATION = "UNKNOWN_DEVIATION"

_SETTING_CATEGORIES = (
    BRIGHTNESS_CHANGE,
    CONTRAST_CHANGE,
    EXPOSURE_GAMMA_CHANGE,
    FOV_ZOOM_CHANGE,
)

ALERT_MESSAGES = {
    BRIGHTNESS_CHANGE: "Brightness changed",
    CONTRAST_CHANGE: "Contrast changed",
    EXPOSURE_GAMMA_CHANGE: "Exposure/gamma setting changed",
    FOV_ZOOM_CHANGE: "Field of view changed \u2014 possible zoom or pan",
    UNKNOWN_DEVIATION: "Unclassified deviation from normal settings",
    NORMAL: "No deviation",
}

MIN_ORB_MATCHES = 8

MAX_COSINE_DISTANCE = 0.35

def _cosine_distance(a: np.ndarray, b: np.ndarray) -> float:
    denom = (np.linalg.norm(a) * np.linalg.norm(b)) or 1e-8
    return float(1.0 - np.dot(a, b) / denom)

def _apply_brightness(frame: np.ndarray, factor: float) -> np.ndarray:
    return np.clip(frame.astype(np.float32) * factor, 0, 255).astype(np.uint8)

def _apply_contrast_stretch(frame: np.ndarray, factor: float) -> np.ndarray:
    f = frame.astype(np.float32)
    mean = f.mean()
    return np.clip((f - mean) * factor + mean, 0, 255).astype(np.uint8)

def _apply_gamma(frame: np.ndarray, gamma: float) -> np.ndarray:

    normalized = frame.astype(np.float32) / 255.0
    corrected = np.power(normalized, gamma)
    return np.clip(corrected * 255.0, 0, 255).astype(np.uint8)

def _apply_zoom(frame: np.ndarray, center_fraction: float) -> np.ndarray:
    h, w = frame.shape[:2]
    crop_h, crop_w = int(h * center_fraction), int(w * center_fraction)
    y0, x0 = (h - crop_h) // 2, (w - crop_w) // 2
    cropped = frame[y0:y0 + crop_h, x0:x0 + crop_w]
    return cv2.resize(cropped, (w, h), interpolation=cv2.INTER_LINEAR)

_KNOWN_TRANSFORMS = [
    (BRIGHTNESS_CHANGE, lambda f: _apply_brightness(f, 1.15)),
    (BRIGHTNESS_CHANGE, lambda f: _apply_brightness(f, 0.85)),
    (CONTRAST_CHANGE, lambda f: _apply_contrast_stretch(f, 1.2)),
    (CONTRAST_CHANGE, lambda f: _apply_contrast_stretch(f, 0.75)),
    (EXPOSURE_GAMMA_CHANGE, lambda f: _apply_gamma(f, 0.6)),
    (EXPOSURE_GAMMA_CHANGE, lambda f: _apply_gamma(f, 1.6)),
    (FOV_ZOOM_CHANGE, lambda f: _apply_zoom(f, 0.7)),
    (FOV_ZOOM_CHANGE, lambda f: _apply_zoom(f, 0.5)),
]

@dataclass
class StatsVector:
    mean_brightness: float
    contrast: float
    histogram: np.ndarray
    edge_density: float
    keypoints: list = field(default_factory=list)
    descriptors: Optional[np.ndarray] = None

@dataclass
class FSSMResult:
    node_id: str
    label: str
    confidence: float
    scores: dict
    message: str
    needs_background_reset: bool

class FSSM:

    def __init__(self, node_id: str, rng_seed: int = 0, enable_fov_detection: bool = False):

        self.node_id = node_id
        self._orb = cv2.ORB_create()
        self._matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
        self._edr_signal = EDRSignal(node_id)
        self._rng = random.Random(rng_seed)
        self.enable_fov_detection = enable_fov_detection

        self.baseline: Optional[StatsVector] = None

        self._signatures: dict[str, np.ndarray] = {}

        self._normal_centroid: Optional[np.ndarray] = None

        self._feature_scale: Optional[np.ndarray] = None

    def calibrate(self, frames: list[np.ndarray]) -> None:
        if len(frames) < 5:
            raise ValueError("FSSM.calibrate needs at least 5 frames to build a usable baseline "
                              f"(got {len(frames)}) — the Bible's demo target is ~30-50")

        baseline_frame = frames[len(frames) // 2]
        self.baseline = self._extract_stats(baseline_frame)

        transform_deltas = self._collect_transform_deltas(frames)
        noise_deltas = self._collect_noise_deltas(frames)

        all_deltas = np.stack(
            [v for vecs in transform_deltas.values() for v in vecs] + noise_deltas
        )

        self._feature_scale = np.maximum(all_deltas.std(axis=0), 1e-4)

        self._signatures = {
            label: np.mean(np.stack(vecs), axis=0) / self._feature_scale
            for label, vecs in transform_deltas.items() if vecs
        }
        self._normal_centroid = np.mean(np.stack(noise_deltas), axis=0) / self._feature_scale

    def _collect_transform_deltas(self, frames: list[np.ndarray]) -> dict[str, list[np.ndarray]]:
        deltas_by_label: dict[str, list[np.ndarray]] = {c: [] for c in _SETTING_CATEGORIES}

        sample_frames = frames if len(frames) <= 10 else self._rng.sample(frames, 10)
        for frame in sample_frames:
            frame_stats = self._extract_stats(frame)
            for label, transform in _KNOWN_TRANSFORMS:
                transformed = transform(frame)
                transformed_stats = self._extract_stats(transformed)
                deltas_by_label[label].append(self._delta_vector(frame_stats, transformed_stats))

        return deltas_by_label

    def _collect_noise_deltas(self, frames: list[np.ndarray]) -> list[np.ndarray]:
        if len(frames) < 2:
            return [np.zeros(5, dtype=np.float64)]

        pairs = min(8, len(frames) - 1)
        deltas = []
        for i in range(pairs):
            a = self._extract_stats(frames[i])
            b = self._extract_stats(frames[i + 1])
            deltas.append(self._delta_vector(a, b))
        return deltas

    def classify(self, frame: np.ndarray) -> FSSMResult:
        if self.baseline is None:
            raise RuntimeError("FSSM.classify called before calibrate() — call calibrate() at node startup")

        live_stats = self._extract_stats(frame)
        live_delta = self._delta_vector(self.baseline, live_stats) / self._feature_scale

        candidates = dict(self._signatures)
        if not self.enable_fov_detection:
            candidates.pop(FOV_ZOOM_CHANGE, None)
        candidates[NORMAL] = self._normal_centroid
        scores = {label: _cosine_distance(live_delta, vec) for label, vec in candidates.items()}

        best_label = min(scores, key=scores.get)
        best_distance = scores[best_label]

        if best_distance > MAX_COSINE_DISTANCE:
            label = UNKNOWN_DEVIATION
            confidence = 0.0
        else:
            label = best_label
            confidence = max(0.0, 1.0 - best_distance)

        return FSSMResult(
            node_id=self.node_id,
            label=label,
            confidence=confidence,
            scores=scores,
            message=ALERT_MESSAGES[label],
            needs_background_reset=(label == FOV_ZOOM_CHANGE),
        )

    def _extract_stats(self, frame: np.ndarray) -> StatsVector:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if frame.ndim == 3 else frame

        mean_brightness = float(gray.mean())
        contrast = float(gray.std())
        histogram = _intensity_histogram(frame)
        edge_density = self._edr_signal.compute(frame).edr

        keypoints, descriptors = self._orb.detectAndCompute(gray, None)
        keypoints = keypoints or []

        return StatsVector(
            mean_brightness=mean_brightness,
            contrast=contrast,
            histogram=histogram,
            edge_density=edge_density,
            keypoints=keypoints,
            descriptors=descriptors,
        )

    def _fov_scale_ratio_delta(self, baseline: StatsVector, live: StatsVector) -> float:

        if baseline.descriptors is None or live.descriptors is None:
            return 0.0
        if len(baseline.keypoints) < MIN_ORB_MATCHES or len(live.keypoints) < MIN_ORB_MATCHES:
            return 0.0

        matches = self._matcher.match(baseline.descriptors, live.descriptors)
        if len(matches) < MIN_ORB_MATCHES:
            return 0.0

        matches = sorted(matches, key=lambda m: m.distance)[:min(len(matches), 40)]
        base_pts = np.array([baseline.keypoints[m.queryIdx].pt for m in matches])
        live_pts = np.array([live.keypoints[m.trainIdx].pt for m in matches])

        base_centroid, live_centroid = base_pts.mean(axis=0), live_pts.mean(axis=0)
        base_spread = np.linalg.norm(base_pts - base_centroid, axis=1)
        live_spread = np.linalg.norm(live_pts - live_centroid, axis=1)

        base_median = float(np.median(base_spread)) or 1e-6
        live_median = float(np.median(live_spread))
        return (live_median / base_median) - 1.0

    def _delta_vector(self, baseline: StatsVector, other: StatsVector) -> np.ndarray:

        mean_delta = abs(other.mean_brightness - baseline.mean_brightness) / 255.0
        contrast_delta = abs(other.contrast - baseline.contrast) / 128.0
        hist_dissimilarity = 1.0 - float(
            cv2.compareHist(baseline.histogram, other.histogram, cv2.HISTCMP_INTERSECT)
        )
        edge_density_delta = abs(other.edge_density - baseline.edge_density)
        fov_scale_delta = abs(self._fov_scale_ratio_delta(baseline, other)) if self.enable_fov_detection else 0.0

        return np.array([mean_delta, contrast_delta, hist_dissimilarity, edge_density_delta, fov_scale_delta])
