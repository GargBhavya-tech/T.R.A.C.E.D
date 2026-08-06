import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from detection.image_settings_signal import ImageSettingsSignal

FPS = 10.0

def _make_frame(brightness: float, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(1000 + seed)
    return np.clip(rng.normal(brightness, 20, (80, 80, 3)), 0, 255).astype(np.uint8)

def _feed(sig: ImageSettingsSignal, brightness: float, n_frames: int, t0: float) -> tuple:

    t = t0
    result = None
    for i in range(n_frames):
        result = sig.compute(_make_frame(brightness, seed=i), now=t)
        t += 1.0 / FPS
    return result, t

def test_steady_state_never_triggers():
    sig = ImageSettingsSignal("node", confirm_seconds=4.0, warmup_frames=15)
    result, _ = _feed(sig, brightness=120, n_frames=60, t0=0.0)
    assert not result.triggered
    assert result.brightness_dev < 0.05

def test_transient_flicker_shorter_than_confirm_window_never_triggers():

    sig = ImageSettingsSignal("node", confirm_seconds=4.0, warmup_frames=15)
    _, t = _feed(sig, brightness=120, n_frames=60, t0=0.0)
    result, t = _feed(sig, brightness=210, n_frames=15, t0=t)
    assert not result.triggered
    result, t = _feed(sig, brightness=120, n_frames=20, t0=t)
    assert not result.triggered

def test_sustained_deviation_past_confirm_window_triggers():

    sig = ImageSettingsSignal("node", confirm_seconds=4.0, warmup_frames=15)
    _, t = _feed(sig, brightness=120, n_frames=60, t0=0.0)
    result, t = _feed(sig, brightness=210, n_frames=60, t0=t)
    assert result.triggered
    assert result.brightness_dev > 0.30

def test_triggers_at_the_confirm_boundary_not_before():

    sig = ImageSettingsSignal("node", confirm_seconds=2.0, warmup_frames=15)
    _, t = _feed(sig, brightness=120, n_frames=30, t0=0.0)
    deviant_start = t

    result = None
    while t - deviant_start < 2.0:
        result = sig.compute(_make_frame(210, seed=int(t * 100)), now=t)
        t += 1.0 / FPS
    assert not result.triggered, "must not confirm before the window elapses"

    result = sig.compute(_make_frame(210, seed=999), now=t)
    assert result.triggered, "must confirm once sustained deviation reaches the window"

def test_slow_legitimate_drift_does_not_falsely_confirm():

    sig = ImageSettingsSignal("node", confirm_seconds=4.0, warmup_frames=15,
                               relative_dev_threshold=0.30, alpha=0.05)
    t = 0.0
    result = None

    for i in range(400):
        brightness = 120 + (40 * i / 400)
        result = sig.compute(_make_frame(brightness, seed=i % 30), now=t)
        t += 1.0 / FPS
    assert not result.triggered, "gradual legitimate drift falsely confirmed as a settings change"

def test_reset_baseline_to_current_stops_immediate_re_trigger():
    sig = ImageSettingsSignal("node", confirm_seconds=1.0, warmup_frames=15)
    _, t = _feed(sig, brightness=120, n_frames=30, t0=0.0)
    result, t = _feed(sig, brightness=210, n_frames=15, t0=t)
    assert result.triggered

    sig.reset_baseline_to_current(_make_frame(210, seed=1))
    result = sig.compute(_make_frame(210, seed=2), now=t)
    assert not result.triggered, "baseline reset should stop it re-firing on the same now-normal condition"
