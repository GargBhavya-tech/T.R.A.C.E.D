from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np

from detection.calibration import CalibrationSnapshot, HIST_BINS

BRIGHTNESS_CHANGE = "BRIGHTNESS_CHANGE"
CONTRAST_CHANGE = "CONTRAST_CHANGE"
EXPOSURE_GAMMA_CHANGE = "EXPOSURE_GAMMA_CHANGE"
UNKNOWN_DEVIATION = "UNKNOWN_DEVIATION"

ALL_FSSM_LABELS = (BRIGHTNESS_CHANGE, CONTRAST_CHANGE, EXPOSURE_GAMMA_CHANGE, UNKNOWN_DEVIATION)

DEFAULT_DEV_THRESHOLD: float = 0.20

DEFAULT_CV_STABLE_THRESHOLD: float = 0.15

DEFAULT_HIST_SHAPE_THRESHOLD: float = 0.70

DEFAULT_CONFIRM_SECONDS: float = 5.0

@dataclass
class FSSMResult:
    node_id: str
    frame_index: int

    brightness_mean: float
    contrast_std: float

    brightness_delta: float
    contrast_delta: float
    cv_delta: float
    hist_shape_score: float

    deviation_label: Optional[str]
    sustained_frames: int
    triggered: bool

    max_dev: float

def _classify(
    brightness_delta: float,
    contrast_delta: float,
    cv_delta: float,
    hist_shape_score: float,
    dev_threshold: float,
    cv_stable_threshold: float,
    hist_shape_threshold: float,
) -> Optional[str]:

    bright_dev = abs(brightness_delta)
    contrast_dev = abs(contrast_delta)
    max_dev = max(bright_dev, contrast_dev)

    if max_dev < dev_threshold:
        return None

    bright_sig = bright_dev >= dev_threshold
    contrast_sig = contrast_dev >= dev_threshold

    if bright_sig and not contrast_sig:
        return BRIGHTNESS_CHANGE

    if bright_sig and contrast_sig and abs(cv_delta) <= cv_stable_threshold:

        return BRIGHTNESS_CHANGE

    if contrast_sig and not bright_sig:
        return CONTRAST_CHANGE

    if bright_sig and contrast_sig and abs(cv_delta) > cv_stable_threshold:
        return EXPOSURE_GAMMA_CHANGE

    if (bright_sig and contrast_sig
            and hist_shape_score < hist_shape_threshold):
        return EXPOSURE_GAMMA_CHANGE

    return UNKNOWN_DEVIATION

class FSSMSignal:

    def __init__(
        self,
        node_id: str,
        calibration: CalibrationSnapshot,
        dev_threshold: float = DEFAULT_DEV_THRESHOLD,
        cv_stable_threshold: float = DEFAULT_CV_STABLE_THRESHOLD,
        hist_shape_threshold: float = DEFAULT_HIST_SHAPE_THRESHOLD,
        confirm_seconds: float = DEFAULT_CONFIRM_SECONDS,
    ):
        self.node_id = node_id
        self.dev_threshold = dev_threshold
        self.cv_stable_threshold = cv_stable_threshold
        self.hist_shape_threshold = hist_shape_threshold
        self.confirm_seconds = confirm_seconds

        self._frame_index = 0
        self._deviant_since: Optional[float] = None
        self._current_label: Optional[str] = None
        self._sustained_frames: int = 0

        self._update_baseline(calibration)

    def _update_baseline(self, calibration: CalibrationSnapshot) -> None:

        wf = calibration.whole_frame
        self._base_brightness = wf.brightness_mean
        self._base_contrast = wf.contrast_std
        self._base_hist = wf.hist.copy()

        self._base_cv = wf.contrast_std / max(wf.brightness_mean, 1.0)

    def recalibrate(self, calibration: CalibrationSnapshot) -> None:

        self._update_baseline(calibration)
        self._deviant_since = None
        self._current_label = None
        self._sustained_frames = 0

    @staticmethod
    def _measure(frame_bgr: np.ndarray) -> tuple:

        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY) if frame_bgr.ndim == 3 else frame_bgr
        brightness = float(gray.mean())
        contrast = float(gray.std())
        hist = cv2.calcHist([gray], [0], None, [HIST_BINS], [0, 256]).flatten()
        hist_sum = hist.sum()
        hist = hist / hist_sum if hist_sum > 0 else hist
        return brightness, contrast, hist

    def compute(
        self,
        frame_bgr: np.ndarray,
        now: float,
        dev_threshold: Optional[float] = None,
        cv_stable_threshold: Optional[float] = None,
        hist_shape_threshold: Optional[float] = None,
        confirm_seconds: Optional[float] = None,
    ) -> FSSMResult:

        _dev = dev_threshold if dev_threshold is not None else self.dev_threshold
        _cv = cv_stable_threshold if cv_stable_threshold is not None else self.cv_stable_threshold
        _hist = hist_shape_threshold if hist_shape_threshold is not None else self.hist_shape_threshold
        _confirm = confirm_seconds if confirm_seconds is not None else self.confirm_seconds

        brightness, contrast, hist = self._measure(frame_bgr)

        brightness_delta = (brightness - self._base_brightness) / max(self._base_brightness, 1.0)
        contrast_delta = (contrast - self._base_contrast) / max(self._base_contrast, 1.0)

        live_cv = contrast / max(brightness, 1.0)
        cv_delta = (live_cv - self._base_cv) / max(self._base_cv, 0.001)

        hist_shape_score = float(cv2.compareHist(
            self._base_hist.reshape(-1, 1).astype(np.float32),
            hist.reshape(-1, 1).astype(np.float32),
            cv2.HISTCMP_CORREL,
        ))

        deviation_label = _classify(
            brightness_delta, contrast_delta, cv_delta,
            hist_shape_score, _dev, _cv, _hist,
        )

        max_dev = max(abs(brightness_delta), abs(contrast_delta))

        if deviation_label is None:

            self._deviant_since = None
            self._current_label = None
            self._sustained_frames = 0
        elif deviation_label != self._current_label:

            self._deviant_since = now
            self._current_label = deviation_label
            self._sustained_frames = 1
        else:

            self._sustained_frames += 1

        sustained_duration = (
            (now - self._deviant_since) if self._deviant_since is not None else 0.0
        )
        triggered = (
            deviation_label is not None
            and sustained_duration >= _confirm
        )

        result = FSSMResult(
            node_id=self.node_id,
            frame_index=self._frame_index,
            brightness_mean=brightness,
            contrast_std=contrast,
            brightness_delta=brightness_delta,
            contrast_delta=contrast_delta,
            cv_delta=cv_delta,
            hist_shape_score=hist_shape_score,
            deviation_label=deviation_label,
            sustained_frames=self._sustained_frames,
            triggered=triggered,
            max_dev=max_dev,
        )
        self._frame_index += 1
        return result
