from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from detection.calibration import compute_calibration
from detection.fssm import (
    FSSMSignal,
    _classify,
    BRIGHTNESS_CHANGE,
    CONTRAST_CHANGE,
    EXPOSURE_GAMMA_CHANGE,
    UNKNOWN_DEVIATION,
    DEFAULT_DEV_THRESHOLD,
    DEFAULT_CV_STABLE_THRESHOLD,
    DEFAULT_HIST_SHAPE_THRESHOLD,
    DEFAULT_CONFIRM_SECONDS,
)

FPS = 10.0
CONFIRM_S = 2.0

def _make_textured(brightness: float = 128.0, seed: int = 0) -> np.ndarray:

    rng = np.random.default_rng(seed)
    raw = rng.normal(brightness, 30.0, (160, 160, 3))
    return np.clip(raw, 0, 255).astype(np.uint8)

def _apply_brightness(frame: np.ndarray, scale: float) -> np.ndarray:

    return np.clip(frame.astype(np.float32) * scale, 0, 255).astype(np.uint8)

def _apply_contrast(frame: np.ndarray, scale: float) -> np.ndarray:

    f = frame.astype(np.float32)
    mean = f.mean()
    return np.clip((f - mean) * scale + mean, 0, 255).astype(np.uint8)

def _apply_gamma(frame: np.ndarray, gamma: float) -> np.ndarray:

    f = frame.astype(np.float32) / 255.0
    return np.clip(np.power(f, gamma) * 255.0, 0, 255).astype(np.uint8)

def _make_fssm(frame: Optional[np.ndarray] = None, confirm_s: float = CONFIRM_S) -> FSSMSignal:

    if frame is None:
        frame = _make_textured()
    snap = compute_calibration(frame)
    return FSSMSignal("test", snap, confirm_seconds=confirm_s)

def _feed(
    sig: FSSMSignal,
    frame: np.ndarray,
    n_frames: int,
    t0: float,
) -> tuple:

    t = t0
    result = None
    for _ in range(n_frames):
        result = sig.compute(frame, now=t)
        t += 1.0 / FPS
    return result, t

class TestClassify:

    def test_no_deviation_returns_none(self):
        assert _classify(0.0, 0.0, 0.0, 1.0,
                         DEFAULT_DEV_THRESHOLD, DEFAULT_CV_STABLE_THRESHOLD,
                         DEFAULT_HIST_SHAPE_THRESHOLD) is None

    def test_small_deviation_below_threshold_returns_none(self):

        assert _classify(0.05, 0.00, 0.02, 0.99,
                         DEFAULT_DEV_THRESHOLD, DEFAULT_CV_STABLE_THRESHOLD,
                         DEFAULT_HIST_SHAPE_THRESHOLD) is None

    def test_brightness_dominant_no_contrast(self):

        result = _classify(0.40, 0.05, 0.03, 0.95,
                           DEFAULT_DEV_THRESHOLD, DEFAULT_CV_STABLE_THRESHOLD,
                           DEFAULT_HIST_SHAPE_THRESHOLD)
        assert result == BRIGHTNESS_CHANGE

    def test_brightness_with_cv_preserved(self):

        result = _classify(0.40, 0.38, 0.05, 0.92,
                           DEFAULT_DEV_THRESHOLD, DEFAULT_CV_STABLE_THRESHOLD,
                           DEFAULT_HIST_SHAPE_THRESHOLD)
        assert result == BRIGHTNESS_CHANGE

    def test_contrast_dominant_no_brightness(self):

        result = _classify(0.03, 0.50, 0.40, 0.88,
                           DEFAULT_DEV_THRESHOLD, DEFAULT_CV_STABLE_THRESHOLD,
                           DEFAULT_HIST_SHAPE_THRESHOLD)
        assert result == CONTRAST_CHANGE

    def test_gamma_both_deviate_cv_not_preserved(self):

        result = _classify(0.30, 0.25, 0.35, 0.65,
                           DEFAULT_DEV_THRESHOLD, DEFAULT_CV_STABLE_THRESHOLD,
                           DEFAULT_HIST_SHAPE_THRESHOLD)
        assert result == EXPOSURE_GAMMA_CHANGE

    def test_distorted_histogram_triggers_gamma(self):

        result = _classify(0.25, 0.20, 0.20, 0.50,
                           DEFAULT_DEV_THRESHOLD, DEFAULT_CV_STABLE_THRESHOLD,
                           DEFAULT_HIST_SHAPE_THRESHOLD)
        assert result == EXPOSURE_GAMMA_CHANGE

class TestFSSMSteadyState:
    def test_steady_state_never_triggers(self):

        sig = _make_fssm()
        baseline = _make_textured()
        result, _ = _feed(sig, baseline, n_frames=50, t0=0.0)
        assert not result.triggered
        assert result.deviation_label is None
        assert result.max_dev < DEFAULT_DEV_THRESHOLD

    def test_fresh_signal_not_triggered(self):

        sig = _make_fssm()
        result = sig.compute(_make_textured(), now=0.0)
        assert not result.triggered

class TestFSSMBrightness:
    def test_transient_brightness_spike_never_triggers(self):

        sig = _make_fssm(confirm_s=2.0)
        _, t = _feed(sig, _make_textured(), 20, t0=0.0)
        bright = _apply_brightness(_make_textured(), scale=1.6)
        result, _ = _feed(sig, bright, n_frames=8, t0=t)
        assert not result.triggered, "transient brightness spike must not trigger"

    def test_sustained_brightness_triggers_with_correct_label(self):

        sig = _make_fssm(confirm_s=2.0)
        baseline = _make_textured()
        _, t = _feed(sig, baseline, 20, t0=0.0)
        bright = _apply_brightness(baseline, scale=1.5)
        result, _ = _feed(sig, bright, n_frames=35, t0=t)
        assert result.triggered, "sustained brightness should trigger"
        assert result.deviation_label == BRIGHTNESS_CHANGE, (
            f"expected BRIGHTNESS_CHANGE, got {result.deviation_label}"
        )

    def test_brightness_down_also_triggers(self):

        sig = _make_fssm(confirm_s=2.0)
        baseline = _make_textured(brightness=170.0)
        snap = compute_calibration(baseline)
        sig = FSSMSignal("test", snap, confirm_seconds=2.0)
        _, t = _feed(sig, baseline, 20, t0=0.0)
        dark = _apply_brightness(baseline, scale=0.6)
        result, _ = _feed(sig, dark, n_frames=35, t0=t)
        assert result.triggered
        assert result.deviation_label == BRIGHTNESS_CHANGE

class TestFSSMContrast:
    def test_sustained_contrast_triggers_with_correct_label(self):

        baseline = _make_textured()
        sig = _make_fssm(frame=baseline, confirm_s=2.0)
        _, t = _feed(sig, baseline, 20, t0=0.0)
        high_contrast = _apply_contrast(baseline, scale=1.8)
        result, _ = _feed(sig, high_contrast, n_frames=35, t0=t)
        assert result.triggered, "sustained contrast stretch should trigger"
        assert result.deviation_label == CONTRAST_CHANGE, (
            f"expected CONTRAST_CHANGE, got {result.deviation_label}"
        )

    def test_contrast_squeeze_also_triggers(self):

        baseline = _make_textured()
        sig = _make_fssm(frame=baseline, confirm_s=2.0)
        _, t = _feed(sig, baseline, 20, t0=0.0)
        low_contrast = _apply_contrast(baseline, scale=0.3)
        result, _ = _feed(sig, low_contrast, n_frames=35, t0=t)
        assert result.triggered
        assert result.deviation_label == CONTRAST_CHANGE

class TestFSSMGamma:
    def test_sustained_gamma_triggers_with_correct_label(self):

        baseline = _make_textured(brightness=100.0)
        snap = compute_calibration(baseline)
        sig = FSSMSignal("test", snap, confirm_seconds=2.0)
        _, t = _feed(sig, baseline, 20, t0=0.0)
        gamma_frame = _apply_gamma(baseline, gamma=0.45)
        result, _ = _feed(sig, gamma_frame, n_frames=35, t0=t)
        assert result.triggered, "sustained gamma change should trigger"

        assert result.deviation_label is not None, (
            "gamma change must produce a classification label, not None"
        )

        assert result.deviation_label != CONTRAST_CHANGE, (
            "gamma transform must not be misclassified as CONTRAST_CHANGE"
        )

class TestFSSMSustainTimer:
    def test_triggers_at_confirm_boundary_not_before(self):

        baseline = _make_textured()
        sig = _make_fssm(frame=baseline, confirm_s=2.0)
        _, t = _feed(sig, baseline, 20, t0=0.0)

        bright = _apply_brightness(baseline, scale=1.5)
        deviant_start = t

        result = None
        while t - deviant_start < 2.0:
            result = sig.compute(bright, now=t)
            t += 1.0 / FPS
        assert not result.triggered, "must not trigger before confirm_seconds"

        result = sig.compute(bright, now=t)
        assert result.triggered, "must trigger once sustain crosses confirm_seconds"

    def test_label_change_resets_timer(self):

        baseline = _make_textured()
        sig = _make_fssm(frame=baseline, confirm_s=2.0)
        _, t = _feed(sig, baseline, 20, t0=0.0)

        bright = _apply_brightness(baseline, scale=1.5)
        _, t = _feed(sig, bright, n_frames=15, t0=t)

        high_c = _apply_contrast(baseline, scale=1.8)
        result, _ = _feed(sig, high_c, n_frames=15, t0=t)

        assert not result.triggered, (
            "label change must reset the sustain timer — neither event's "
            "sustain window was long enough to trigger"
        )

    def test_recovery_resets_timer_and_does_not_retrigger(self):

        baseline = _make_textured()
        sig = _make_fssm(frame=baseline, confirm_s=2.0)
        _, t = _feed(sig, baseline, 20, t0=0.0)

        bright = _apply_brightness(baseline, scale=1.5)
        result, t = _feed(sig, bright, n_frames=30, t0=t)
        assert result.triggered

        result, _ = _feed(sig, baseline, n_frames=5, t0=t)
        assert not result.triggered, (
            "returning to baseline must stop triggering"
        )
        assert result.deviation_label is None

class TestFSSMRecalibrate:
    def test_recalibrate_adopts_new_frame_as_baseline(self):

        baseline = _make_textured()
        sig = _make_fssm(frame=baseline, confirm_s=2.0)
        _, t = _feed(sig, baseline, 20, t0=0.0)

        bright = _apply_brightness(baseline, scale=1.5)
        result, t = _feed(sig, bright, 30, t0=t)
        assert result.triggered

        new_snap = compute_calibration(bright)
        sig.recalibrate(new_snap)

        result, _ = _feed(sig, bright, n_frames=30, t0=t)
        assert not result.triggered, (
            "after recalibrate(), the new-baseline frame must not trigger"
        )

    def test_recalibrate_resets_debounce_state(self):

        baseline = _make_textured()
        sig = _make_fssm(frame=baseline, confirm_s=2.0)
        _, t = _feed(sig, baseline, 20, t0=0.0)

        bright = _apply_brightness(baseline, scale=1.5)
        result, t = _feed(sig, bright, 30, t0=t)
        assert result.triggered

        sig.recalibrate(compute_calibration(baseline))

        result = sig.compute(bright, now=t)
        assert not result.triggered, (
            "recalibrate() must reset the debounce timer — first frame after "
            "recalibrate must not instantly trigger even if deviant"
        )

class TestFSSMLowTextureScene:
    def test_flat_frame_does_not_crash(self):

        flat = np.full((160, 160, 3), 128, dtype=np.uint8)
        snap = compute_calibration(flat)
        assert not snap.whole_frame.keypoint_count_usable
        sig = FSSMSignal("test", snap, confirm_seconds=2.0)
        for i in range(30):
            result = sig.compute(flat, now=i / FPS)
        assert not result.triggered

    def test_deviated_flat_frame_still_classifies(self):

        flat_base = np.full((160, 160, 3), 80, dtype=np.uint8)
        snap = compute_calibration(flat_base)
        sig = FSSMSignal("test", snap, confirm_seconds=2.0)
        _, t = _feed(sig, flat_base, 20, t0=0.0)
        flat_bright = np.full((160, 160, 3), 160, dtype=np.uint8)
        result, _ = _feed(sig, flat_bright, n_frames=30, t0=t)
        assert result.triggered

        assert result.deviation_label is not None

class TestFSSMSensitivityConfigIntegration:
    def test_compute_reads_thresholds_per_call(self):

        baseline = _make_textured()
        sig = _make_fssm(frame=baseline, confirm_s=2.0)
        _, t = _feed(sig, baseline, 20, t0=0.0)

        slight_bright = _apply_brightness(baseline, scale=1.05)

        result, _ = _feed(sig, slight_bright, n_frames=30, t0=t)

        sig2 = FSSMSignal("test", compute_calibration(baseline),
                          dev_threshold=0.01, confirm_seconds=2.0)
        _, t2 = _feed(sig2, baseline, 20, t0=0.0)
        result_tight, _ = _feed(sig2, slight_bright, n_frames=30, t0=t2)
        assert result_tight.triggered, "5% shift should trigger with 1% threshold"

        sig3 = FSSMSignal("test", compute_calibration(baseline),
                          dev_threshold=0.50, confirm_seconds=2.0)
        _, t3 = _feed(sig3, baseline, 20, t0=0.0)
        result_loose, _ = _feed(sig3, slight_bright, n_frames=30, t0=t3)
        assert not result_loose.triggered, "5% shift must not trigger with 50% threshold"
