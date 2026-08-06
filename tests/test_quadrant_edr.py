from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from detection.calibration import compute_calibration
from detection.quadrant_edr import (
    QuadrantEDRSignal,
    QuadrantEDRResult,
    MIN_CALIBRATED_EDR_WEIGHT,
)

def _make_textured(h: int = 160, w: int = 160, seed: int = 0) -> np.ndarray:

    rng = np.random.default_rng(seed)
    raw = rng.normal(128, 40, (h, w, 3))
    return np.clip(raw, 0, 255).astype(np.uint8)

def _cover_quadrant(frame: np.ndarray, qi: int, n_quadrants: int = 4) -> np.ndarray:

    from detection.calibration import _quadrant_boxes
    h, w = frame.shape[:2]
    boxes = _quadrant_boxes(h, w, n_quadrants)
    covered = frame.copy()
    y0, y1, x0, x1 = boxes[qi]
    covered[y0:y1, x0:x1] = 60
    return covered

def _make_flat(h: int = 160, w: int = 160, val: int = 128) -> np.ndarray:

    return np.full((h, w, 3), val, dtype=np.uint8)

def _make_signal(frame: np.ndarray) -> QuadrantEDRSignal:
    snap = compute_calibration(frame)
    return QuadrantEDRSignal("test", snap)

class TestQuadrantEDRBasic:
    def test_returns_4_quadrants_by_default(self):
        base = _make_textured()
        sig = _make_signal(base)
        result = sig.compute(base)
        assert len(result.quadrant_drops) == 4
        assert len(result.live_edrs) == 4
        assert len(result.weights) == 4

    def test_steady_state_drops_near_zero(self):

        base = _make_textured()
        sig = _make_signal(base)
        result = sig.compute(base)
        for drop in result.quadrant_drops:
            assert abs(drop) < 0.05, (
                f"steady-state drop should be near zero, got {drop:.4f}"
            )
        assert abs(result.weighted_drop) < 0.05

    def test_single_quadrant_cover_raises_that_quadrant_drop(self):

        base = _make_textured()
        sig = _make_signal(base)
        for qi in range(4):
            covered = _cover_quadrant(base, qi)
            result = sig.compute(covered)
            assert result.quadrant_drops[qi] > 0.30, (
                f"quadrant {qi} covered but drop={result.quadrant_drops[qi]:.3f}, expected >0.30"
            )

    def test_uncovered_quadrants_stay_low_when_one_covered(self):

        base = _make_textured()
        sig = _make_signal(base)
        covered = _cover_quadrant(base, qi=0)
        result = sig.compute(covered)
        for qi in range(1, 4):
            assert result.quadrant_drops[qi] < 0.20, (
                f"uncovered quadrant {qi} shows high drop={result.quadrant_drops[qi]:.3f}"
            )

    def test_max_drop_is_max_of_quadrant_drops(self):
        base = _make_textured()
        sig = _make_signal(base)
        covered = _cover_quadrant(base, qi=2)
        result = sig.compute(covered)
        assert result.max_drop == max(result.quadrant_drops)

    def test_min_drop_is_min_of_quadrant_drops(self):
        base = _make_textured()
        sig = _make_signal(base)
        covered = _cover_quadrant(base, qi=2)
        result = sig.compute(covered)
        assert result.min_drop == min(result.quadrant_drops)

class TestQuadrantEDRWeighting:
    def test_weights_sum_to_one_on_textured_frame(self):
        base = _make_textured()
        snap = compute_calibration(base)
        sig = QuadrantEDRSignal("test", snap)
        result = sig.compute(base)
        assert abs(sum(result.weights) - 1.0) < 1e-9, (
            f"weights should sum to 1.0, got {sum(result.weights):.6f}"
        )

    def test_flat_calibration_frame_sets_has_usable_false(self):

        flat = _make_flat()
        snap = compute_calibration(flat)
        sig = QuadrantEDRSignal("test", snap)
        result = sig.compute(flat)
        assert not result.has_usable_quadrants

    def test_textured_frame_has_usable_quadrants(self):
        base = _make_textured()
        snap = compute_calibration(base)
        sig = QuadrantEDRSignal("test", snap)
        result = sig.compute(base)
        assert result.has_usable_quadrants

    def test_zero_weight_quadrant_excluded_from_weighted_drop(self):

        from detection.calibration import _quadrant_boxes
        h, w = 160, 160
        base = _make_textured(h, w)
        boxes = _quadrant_boxes(h, w, 4)
        y0, y1, x0, x1 = boxes[0]
        base[y0:y1, x0:x1] = 128

        snap = compute_calibration(base)
        sig = QuadrantEDRSignal("test", snap)

        baseline_tl = snap.quadrants[0].edge_density
        assert baseline_tl < MIN_CALIBRATED_EDR_WEIGHT, (
            f"TL baseline EDR {baseline_tl:.5f} should be below floor {MIN_CALIBRATED_EDR_WEIGHT}"
        )
        assert sig._weights[0] == 0.0, "zero-baseline quadrant must get weight 0.0"

class TestQuadrantEDRRecalibrate:
    def test_recalibrate_changes_baseline(self):

        base = _make_textured()
        sig = _make_signal(base)
        covered = _cover_quadrant(base, qi=1)

        result_before = sig.compute(covered)
        assert result_before.quadrant_drops[1] > 0.30

        new_snap = compute_calibration(covered)
        sig.recalibrate(new_snap)

        result_after = sig.compute(covered)
        assert abs(result_after.quadrant_drops[1]) < 0.05, (
            f"after recalibrate, drop should be ~0, got {result_after.quadrant_drops[1]:.3f}"
        )

    def test_recalibrate_updates_weights(self):

        from detection.calibration import _quadrant_boxes
        h, w = 160, 160
        base = _make_textured(h, w)
        sig = _make_signal(base)

        assert all(w_val > 0 for w_val in sig._weights)

        new_base = base.copy()
        boxes = _quadrant_boxes(h, w, 4)
        y0, y1, x0, x1 = boxes[1]
        new_base[y0:y1, x0:x1] = 128
        new_snap = compute_calibration(new_base)
        sig.recalibrate(new_snap)

        assert sig._weights[1] == 0.0, (
            "after recalibrate with flat TR quadrant, TR weight must be 0.0"
        )

class TestQuadrantEDRFlatScene:
    def test_flat_scene_does_not_crash(self):

        flat = _make_flat()
        snap = compute_calibration(flat)
        sig = QuadrantEDRSignal("test", snap)
        result = sig.compute(flat)
        assert isinstance(result, QuadrantEDRResult)
        assert not result.has_usable_quadrants

    def test_frame_index_increments(self):
        base = _make_textured()
        sig = _make_signal(base)
        for i in range(5):
            result = sig.compute(base)
        assert result.frame_index == 4
