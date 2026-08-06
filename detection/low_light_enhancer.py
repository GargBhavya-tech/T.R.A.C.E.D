from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Optional, Tuple

import cv2
import numpy as np

log = logging.getLogger(__name__)

_MODELS_DIR = Path(__file__).resolve().parents[1] / "models"
_ONNX_PATH = _MODELS_DIR / "zero_dce_plus.onnx"

DEFAULT_DARKNESS_THRESHOLD: float = 30.0 / 255.0

def _build_ort_session_options():

    import onnxruntime as ort
    opts = ort.SessionOptions()
    opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    opts.intra_op_num_threads = max(1, (os.cpu_count() or 2) // 2)
    opts.add_session_config_entry("session.allow_spinning", "0")
    return opts

class LowLightEnhancer:

    def __init__(self, session, input_name: str, output_name: str):
        self._session = session
        self._input_name = input_name
        self._output_name = output_name
        log.info("LowLightEnhancer: loaded Zero-DCE++ from %s", _ONNX_PATH)

    @classmethod
    def load(cls) -> Optional["LowLightEnhancer"]:

        if not _ONNX_PATH.exists():
            log.info(
                "LowLightEnhancer: %s not found — running without low-light enhancement. "
                "Run scripts/convert_zero_dce.py to generate the model.",
                _ONNX_PATH,
            )
            return None
        try:
            import onnxruntime as ort
            opts = _build_ort_session_options()
            sess = ort.InferenceSession(str(_ONNX_PATH), sess_options=opts)
            inp = sess.get_inputs()[0].name
            out = sess.get_outputs()[0].name
            return cls(sess, inp, out)
        except Exception as e:
            log.warning("LowLightEnhancer: failed to load ONNX session (%s) — skipping", e)
            return None

    def should_enhance(
        self,
        frame: np.ndarray,
        darkness_threshold: float = DEFAULT_DARKNESS_THRESHOLD,
    ) -> bool:

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
        mean_lum = float(gray.mean()) / 255.0
        return mean_lum < darkness_threshold

    def enhance(
        self,
        frame: np.ndarray,
        darkness_threshold: float = DEFAULT_DARKNESS_THRESHOLD,
    ) -> Tuple[np.ndarray, bool]:

        if not self.should_enhance(frame, darkness_threshold):
            return frame, False

        try:
            enhanced = self._run_onnx(frame)
            return enhanced, True
        except Exception as e:
            log.warning("LowLightEnhancer.enhance() failed (%s) — returning raw frame", e)
            return frame, False

    def _run_onnx(self, frame: np.ndarray) -> np.ndarray:

        h, w = frame.shape[:2]

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        inp = rgb.transpose(2, 0, 1)[np.newaxis, ...]

        out = self._session.run(
            [self._output_name],
            {self._input_name: inp},
        )[0]

        out_hwc = out[0].transpose(1, 2, 0)
        out_hwc = np.clip(out_hwc, 0.0, 1.0)
        out_uint8 = (out_hwc * 255.0).astype(np.uint8)
        return cv2.cvtColor(out_uint8, cv2.COLOR_RGB2BGR)
