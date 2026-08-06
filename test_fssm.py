import cv2
import numpy as np
import pytest

from detection.fssm import (
    ALERT_MESSAGES,
    BRIGHTNESS_CHANGE,
    CONTRAST_CHANGE,
    EXPOSURE_GAMMA_CHANGE,
    FOV_ZOOM_CHANGE,
    FSSM,
    NORMAL,
    UNKNOWN_DEVIATION,
    _apply_brightness,
    _apply_contrast_stretch,
    _apply_gamma,
    _apply_zoom,
)

def _make_scene(seed: int = 5) -> np.ndarray:

    img = np.full((240, 320, 3), (60, 70, 80), dtype=np.uint8)
    r = np.random.default_rng(seed)
    for _ in range(25):
        x, y = r.integers(0, 320), r.integers(0, 240)
        w, h = r.integers(10, 40), r.integers(10, 40)
        color = tuple(int(c) for c in r.integers(0, 255, 3))
        cv2.rectangle(img, (x, y), (x + w, y + h), color, -1)
    return img

def _noisy(base_scene: np.ndarray, seed: int) -> np.ndarray:

    rng = np.random.default_rng(seed)
    noise = rng.normal(0, 4, base_scene.shape).astype(np.int16)
    return np.clip(base_scene.astype(np.int16) + noise, 0, 255).astype(np.uint8)

@pytest.fixture
def calibrated_fssm():
    scene = _make_scene()
    calib_frames = [_noisy(scene, i) for i in range(30)]
    fssm = FSSM("node_test")
    fssm.calibrate(calib_frames)
    return fssm, scene

def test_calibrate_requires_minimum_frames():
    fssm = FSSM("node_test")
    with pytest.raises(ValueError):
        fssm.calibrate([_make_scene()] * 3)

def test_classify_before_calibrate_raises():
    fssm = FSSM("node_test")
    with pytest.raises(RuntimeError):
        fssm.classify(_make_scene())

def test_unchanged_frames_mostly_stay_normal(calibrated_fssm):
    fssm, scene = calibrated_fssm
    labels = [fssm.classify(_noisy(scene, seed)).label for seed in range(900, 920)]
    normal_rate = labels.count(NORMAL) / len(labels)

    assert normal_rate >= 0.75, f"too many false deviations on unchanged frames: {labels}"

@pytest.mark.parametrize("factor", [1.2, 0.8])
def test_brightness_change_detected_both_directions(calibrated_fssm, factor):
    fssm, scene = calibrated_fssm
    frame = _apply_brightness(_noisy(scene, 0), factor)
    result = fssm.classify(frame)
    assert result.label == BRIGHTNESS_CHANGE
    assert result.needs_background_reset is False

@pytest.mark.parametrize("factor", [1.3, 0.7])
def test_contrast_change_detected_both_directions(calibrated_fssm, factor):
    fssm, scene = calibrated_fssm
    frame = _apply_contrast_stretch(_noisy(scene, 0), factor)
    result = fssm.classify(frame)
    assert result.label == CONTRAST_CHANGE

def test_exposure_gamma_change_detected(calibrated_fssm):
    fssm, scene = calibrated_fssm
    frame = _apply_gamma(_noisy(scene, 0), 0.5)
    result = fssm.classify(frame)
    assert result.label == EXPOSURE_GAMMA_CHANGE

def test_fov_detection_disabled_by_default(calibrated_fssm):
    fssm, scene = calibrated_fssm
    assert fssm.enable_fov_detection is False
    frame = _apply_zoom(_noisy(scene, 0), 0.6)

    result = fssm.classify(frame)
    assert result.label != FOV_ZOOM_CHANGE
    assert result.needs_background_reset is False

def test_needs_background_reset_flag_is_exclusive_to_fov_label():

    fssm = FSSM("node_test", enable_fov_detection=True)
    scene = _make_scene()
    fssm.calibrate([_noisy(scene, i) for i in range(30)])

    labels_seen = set()
    for seed in list(range(900, 905)) + [None]:
        frame = _noisy(scene, seed) if seed is not None else _apply_zoom(_noisy(scene, 0), 0.5)
        result = fssm.classify(frame)
        labels_seen.add(result.label)
        assert result.needs_background_reset == (result.label == FOV_ZOOM_CHANGE)

    assert len(labels_seen) >= 1

def test_every_label_has_an_alert_message():
    for label in (BRIGHTNESS_CHANGE, CONTRAST_CHANGE, EXPOSURE_GAMMA_CHANGE,
                  FOV_ZOOM_CHANGE, UNKNOWN_DEVIATION, NORMAL):
        assert label in ALERT_MESSAGES
        assert ALERT_MESSAGES[label]
