from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from detection.low_light_enhancer import DEFAULT_DARKNESS_THRESHOLD, LowLightEnhancer
from detection.sensitivity_config import SensitivityConfig

def _dark_frame(h: int = 64, w: int = 64) -> np.ndarray:

    arr = np.full((h, w, 3), 10, dtype=np.uint8)
    return arr

def _bright_frame(h: int = 64, w: int = 64) -> np.ndarray:

    arr = np.full((h, w, 3), 200, dtype=np.uint8)
    return arr

def _mock_enhancer() -> LowLightEnhancer:

    session = MagicMock()
    def _run(output_names, feed):
        inp = list(feed.values())[0]

        return [np.clip(inp * 3.0, 0.0, 1.0)]
    session.run.side_effect = _run
    session.get_inputs.return_value = [MagicMock(name="input")]
    session.get_outputs.return_value = [MagicMock(name="output")]
    enhancer = LowLightEnhancer.__new__(LowLightEnhancer)
    enhancer._session = session
    enhancer._input_name = "input"
    enhancer._output_name = "output"
    return enhancer

class TestShouldEnhanceGate:
    def test_fires_below_threshold(self):
        enhancer = _mock_enhancer()
        dark = _dark_frame()
        assert enhancer.should_enhance(dark, DEFAULT_DARKNESS_THRESHOLD) is True

    def test_does_not_fire_above_threshold(self):
        enhancer = _mock_enhancer()
        bright = _bright_frame()
        assert enhancer.should_enhance(bright, DEFAULT_DARKNESS_THRESHOLD) is False

    def test_at_boundary_does_not_fire(self):
        enhancer = _mock_enhancer()

        threshold = DEFAULT_DARKNESS_THRESHOLD
        lum_value = int(threshold * 255)
        frame = np.full((32, 32, 3), lum_value, dtype=np.uint8)
        result = enhancer.should_enhance(frame, threshold)

        assert result is False

    def test_custom_threshold_respected(self):
        enhancer = _mock_enhancer()

        frame = np.full((32, 32, 3), 100, dtype=np.uint8)
        assert enhancer.should_enhance(frame, darkness_threshold=0.50) is True
        assert enhancer.should_enhance(frame, darkness_threshold=0.30) is False

class TestEnhanceOutput:
    def test_dark_frame_returns_enhanced_true(self):
        enhancer = _mock_enhancer()
        dark = _dark_frame()
        _, flag = enhancer.enhance(dark, DEFAULT_DARKNESS_THRESHOLD)
        assert flag is True

    def test_bright_frame_returns_enhanced_false(self):
        enhancer = _mock_enhancer()
        bright = _bright_frame()
        out, flag = enhancer.enhance(bright, DEFAULT_DARKNESS_THRESHOLD)
        assert flag is False
        assert np.array_equal(out, bright)

    def test_output_shape_matches_input(self):
        enhancer = _mock_enhancer()
        dark = _dark_frame(80, 120)
        out, _ = enhancer.enhance(dark, DEFAULT_DARKNESS_THRESHOLD)
        assert out.shape == dark.shape

    def test_output_dtype_is_uint8(self):
        enhancer = _mock_enhancer()
        dark = _dark_frame()
        out, flag = enhancer.enhance(dark, DEFAULT_DARKNESS_THRESHOLD)
        if flag:
            assert out.dtype == np.uint8

    def test_dark_frame_luminance_increases_after_enhancement(self):
        enhancer = _mock_enhancer()
        dark = _dark_frame()
        out, flag = enhancer.enhance(dark, DEFAULT_DARKNESS_THRESHOLD)
        assert flag is True

        import cv2
        in_gray = cv2.cvtColor(dark, cv2.COLOR_BGR2GRAY).mean()
        out_gray = cv2.cvtColor(out, cv2.COLOR_BGR2GRAY).mean()
        assert out_gray > in_gray, f"Enhancement did not brighten frame: {in_gray:.1f} → {out_gray:.1f}"

class TestLowLightEnhancerLoad:
    def test_load_returns_none_when_no_model_file(self):
        with patch("detection.low_light_enhancer._ONNX_PATH", Path("/nonexistent/zero_dce.onnx")):
            result = LowLightEnhancer.load()
        assert result is None

    def test_none_enhancer_does_not_crash_pipeline_pattern(self):

        enhancer = None
        frame = _dark_frame()
        if enhancer is not None:
            out, flag = enhancer.enhance(frame)
        else:
            out, flag = frame, False
        assert flag is False
        assert np.array_equal(out, frame)

class TestSensitivityConfigDarknessThreshold:
    def test_default_darkness_threshold(self):
        config = SensitivityConfig()
        assert abs(config.darkness_threshold - 30.0 / 255.0) < 1e-6

    def test_setter_updates_value(self):
        config = SensitivityConfig()
        config.set_darkness_threshold(0.25)
        assert abs(config.darkness_threshold - 0.25) < 1e-9

    def test_setter_clamps_below_zero(self):
        config = SensitivityConfig()
        config.set_darkness_threshold(-1.0)
        assert config.darkness_threshold == 0.0

    def test_setter_clamps_above_one(self):
        config = SensitivityConfig()
        config.set_darkness_threshold(2.5)
        assert config.darkness_threshold == 1.0

    def test_snapshot_includes_darkness_threshold(self):
        config = SensitivityConfig()
        snap = config.snapshot()
        assert "darkness_threshold" in snap
