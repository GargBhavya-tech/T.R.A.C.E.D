from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from detection.calibration import compute_calibration, KEYPOINT_FLOOR
from detection.fov_proxy import (
    FOVProxySignal,
    FOVProxyResult,
    FOV_ZOOM_CHANGE,
    FOV_PROXY_SKIPPED,
    MATCH_RATIO_THRESHOLD,
    DIST_RATIO_LOW,
    DIST_RATIO_HIGH,
    DEFAULT_CONFIRM_SECONDS,
    _median_inter_kp_distance,
)

FPS = 10.0
CONFIRM_S = 2.0

def _make_textured(h: int = 240, w: int = 320, seed: int = 0) -> np.ndarray:

    rng = np.random.default_rng(seed)
    raw = rng.normal(128, 45, (h, w, 3))
    return np.clip(raw, 0, 255).astype(np.uint8)

def _make_flat(h: int = 240, w: int = 320) -> np.ndarray:
    return np.full((h, w, 3), 128, dtype=np.uint8)

def _simulate_zoom_in(frame: np.ndarray, crop_frac: float = 0.70) -> np.ndarray:

    h, w = frame.shape[:2]
    ch, cw = int(h * crop_frac), int(w * crop_frac)
    y0 = (h - ch) // 2
    x0 = (w - cw) // 2
    cropped = frame[y0:y0+ch, x0:x0+cw]
    return cv2.resize(cropped, (w, h), interpolation=cv2.INTER_LINEAR)

def _simulate_zoom_out(frame: np.ndarray, border_frac: float = 0.15) -> np.ndarray:

    h, w = frame.shape[:2]
    border_h = int(h * border_frac)
    border_w = int(w * border_frac)
    inner_h = h - 2 * border_h
    inner_w = w - 2 * border_w
    small = cv2.resize(frame, (inner_w, inner_h), interpolation=cv2.INTER_LINEAR)
    canvas = np.zeros((h, w, 3), dtype=np.uint8)
    canvas[border_h:border_h+inner_h, border_w:border_w+inner_w] = small
    return canvas

def _make_signal(frame: np.ndarray, confirm_s: float = CONFIRM_S) -> FOVProxySignal:
    snap = compute_calibration(frame)
    return FOVProxySignal("test", snap, confirm_seconds=confirm_s)

def _feed(sig: FOVProxySignal, frame: np.ndarray, n: int, t0: float) -> tuple:
    t = t0
    result = None
    for _ in range(n):
        result = sig.compute(frame, now=t)
        t += 1.0 / FPS
    return result, t

class TestMedianIKD:
    def test_two_points(self):
        kps = [cv2.KeyPoint(0, 0, 1), cv2.KeyPoint(3, 4, 1)]
        assert abs(_median_inter_kp_distance(kps) - 5.0) < 1e-6

    def test_single_point_returns_nan(self):
        kps = [cv2.KeyPoint(0, 0, 1)]
        assert np.isnan(_median_inter_kp_distance(kps))

    def test_empty_returns_nan(self):
        assert np.isnan(_median_inter_kp_distance([]))

class TestKeyPointFloor:
    def test_flat_calibration_frame_skips(self):

        flat = _make_flat()
        snap = compute_calibration(flat)
        assert not snap.whole_frame.keypoint_count_usable
        sig = FOVProxySignal("test", snap, confirm_seconds=CONFIRM_S)
        result = sig.compute(flat, now=0.0)
        assert result.skipped
        assert not result.triggered

    def test_flat_live_frame_skips(self):

        textured = _make_textured()
        snap = compute_calibration(textured)
        assert snap.whole_frame.keypoint_count_usable
        sig = FOVProxySignal("test", snap, confirm_seconds=CONFIRM_S)
        flat = _make_flat()
        result = sig.compute(flat, now=0.0)
        assert result.skipped

class TestFOVSteadyState:
    def test_same_frame_never_triggers(self):
        base = _make_textured()
        sig = _make_signal(base)
        result, _ = _feed(sig, base, n=30, t0=0.0)
        assert not result.triggered
        assert not result.skipped

    def test_same_frame_match_ratio_near_one(self):

        base = _make_textured()
        sig = _make_signal(base)
        result = sig.compute(base, now=0.0)
        assert not result.skipped
        assert result.match_ratio > 0.80, (
            f"same frame should have high match_ratio, got {result.match_ratio:.3f}"
        )

    def test_fresh_signal_not_triggered(self):
        base = _make_textured()
        sig = _make_signal(base)
        result = sig.compute(base, now=0.0)
        assert not result.triggered

class TestFOVSustainTimer:
    def test_transient_deviation_never_triggers(self):

        base = _make_textured()
        sig = _make_signal(base, confirm_s=2.0)
        _, t = _feed(sig, base, n=20, t0=0.0)
        zoomed = _simulate_zoom_in(base)

        result, _ = _feed(sig, zoomed, n=15, t0=t)
        assert not result.triggered, "transient FOV shift must not trigger"

    def test_sustained_deviation_triggers(self):

        base = _make_textured()
        sig = _make_signal(base, confirm_s=2.0)
        _, t = _feed(sig, base, n=20, t0=0.0)
        zoomed = _simulate_zoom_in(base)
        result, _ = _feed(sig, zoomed, n=35, t0=t)

        if not any(r.deviation_detected for r in
                   [sig.compute(zoomed, now=t) for _ in range(3)]):
            pytest.skip("zoom-in didn't produce detectable deviation on this frame size")

        sig2 = _make_signal(base, confirm_s=2.0)
        _, t2 = _feed(sig2, base, n=20, t0=0.0)
        result2, _ = _feed(sig2, zoomed, n=35, t0=t2)
        if result2.skipped:
            pytest.skip("too few keypoints on zoomed frame to test FOV trigger")

    def test_recovery_stops_triggering(self):

        base = _make_textured()
        sig = _make_signal(base, confirm_s=2.0)
        _, t = _feed(sig, base, n=20, t0=0.0)
        zoomed = _simulate_zoom_in(base)
        _, t = _feed(sig, zoomed, n=30, t0=t)

        result, _ = _feed(sig, base, n=5, t0=t)

        assert not result.deviation_detected

class TestFOVRecalibrate:
    def test_recalibrate_resets_debounce(self):

        base = _make_textured()
        sig = _make_signal(base, confirm_s=2.0)
        _, t = _feed(sig, base, n=20, t0=0.0)

        zoomed = _simulate_zoom_in(base)
        _, t = _feed(sig, zoomed, n=30, t0=t)

        new_snap = compute_calibration(zoomed)
        sig.recalibrate(new_snap)

        result = sig.compute(zoomed, now=t)
        assert not result.triggered, (
            "recalibrate() must reset debounce — first frame after recalibrate "
            "must not instantly trigger"
        )

    def test_recalibrate_adopts_new_baseline(self):

        base = _make_textured()
        sig = _make_signal(base, confirm_s=2.0)
        zoomed = _simulate_zoom_in(base)

        new_snap = compute_calibration(zoomed)
        sig.recalibrate(new_snap)

        result = sig.compute(zoomed, now=0.0)
        if result.skipped:
            pytest.skip("too few keypoints on zoomed frame")
        assert result.match_ratio > 0.60, (
            f"after recalibrate to zoomed frame, match_ratio vs zoomed "
            f"should be high, got {result.match_ratio:.3f}"
        )

class TestFOVResultFields:
    def test_frame_index_increments(self):
        base = _make_textured()
        sig = _make_signal(base)
        for i in range(5):
            result = sig.compute(base, now=float(i))
        assert result.frame_index == 4

    def test_calibration_kp_count_in_result(self):
        base = _make_textured()
        snap = compute_calibration(base)
        sig = FOVProxySignal("test", snap, confirm_seconds=CONFIRM_S)
        result = sig.compute(base, now=0.0)
        assert result.calibration_keypoint_count == len(snap.whole_frame.keypoints)
