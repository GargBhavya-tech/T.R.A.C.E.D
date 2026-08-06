from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np

@dataclass
class ImageSettingsResult:
    node_id: str
    frame_index: int
    brightness_mean: float
    contrast_std: float
    saturation_mean: float
    brightness_dev: float
    contrast_dev: float
    saturation_dev: float
    sustained_frames: int
    triggered: bool

class ImageSettingsSignal:

    def __init__(
        self,
        node_id: str,
        alpha: float = 0.02,
        relative_dev_threshold: float = 0.30,
        confirm_seconds: float = 4.0,
        warmup_frames: int = 15,
    ):
        self.node_id = node_id
        self.alpha = alpha
        self.relative_dev_threshold = relative_dev_threshold
        self.confirm_seconds = confirm_seconds
        self.warmup_frames = warmup_frames

        self._baseline_brightness: Optional[float] = None
        self._baseline_contrast: Optional[float] = None
        self._baseline_saturation: Optional[float] = None
        self._frame_index = 0
        self._warmup_count = 0

        self._deviant_since: Optional[float] = None
        self._sustained_frames = 0

    @staticmethod
    def _measure(frame_bgr: np.ndarray) -> tuple[float, float, float]:
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
        brightness_mean = float(gray.mean())
        contrast_std = float(gray.std())
        saturation_mean = float(hsv[:, :, 1].mean())
        return brightness_mean, contrast_std, saturation_mean

    @staticmethod
    def _rel_dev(current: float, baseline: float) -> float:
        if baseline <= 1e-6:
            return 0.0
        return abs(current - baseline) / baseline

    def compute(
        self,
        frame_bgr: np.ndarray,
        now: float,
        relative_dev_threshold: Optional[float] = None,
        confirm_seconds: Optional[float] = None,
    ) -> ImageSettingsResult:

        dev_threshold = relative_dev_threshold if relative_dev_threshold is not None else self.relative_dev_threshold
        sustain_seconds = confirm_seconds if confirm_seconds is not None else self.confirm_seconds

        brightness, contrast, saturation = self._measure(frame_bgr)

        if self._warmup_count < self.warmup_frames or self._baseline_brightness is None:
            self._warmup_count += 1
            self._baseline_brightness = brightness if self._baseline_brightness is None else (
                self._baseline_brightness + brightness) / 2
            self._baseline_contrast = contrast if self._baseline_contrast is None else (
                self._baseline_contrast + contrast) / 2
            self._baseline_saturation = saturation if self._baseline_saturation is None else (
                self._baseline_saturation + saturation) / 2
            result = ImageSettingsResult(
                node_id=self.node_id, frame_index=self._frame_index,
                brightness_mean=brightness, contrast_std=contrast, saturation_mean=saturation,
                brightness_dev=0.0, contrast_dev=0.0, saturation_dev=0.0,
                sustained_frames=0, triggered=False,
            )
            self._frame_index += 1
            return result

        brightness_dev = self._rel_dev(brightness, self._baseline_brightness)
        contrast_dev = self._rel_dev(contrast, self._baseline_contrast)
        saturation_dev = self._rel_dev(saturation, self._baseline_saturation)

        is_deviant_now = (
            brightness_dev > dev_threshold
            or contrast_dev > dev_threshold
            or saturation_dev > dev_threshold
        )

        if is_deviant_now:
            if self._deviant_since is None:
                self._deviant_since = now
            self._sustained_frames += 1
        else:
            self._deviant_since = None
            self._sustained_frames = 0

            self._baseline_brightness += self.alpha * (brightness - self._baseline_brightness)
            self._baseline_contrast += self.alpha * (contrast - self._baseline_contrast)
            self._baseline_saturation += self.alpha * (saturation - self._baseline_saturation)

        sustained_duration = (now - self._deviant_since) if self._deviant_since is not None else 0.0
        triggered = is_deviant_now and sustained_duration >= sustain_seconds

        result = ImageSettingsResult(
            node_id=self.node_id, frame_index=self._frame_index,
            brightness_mean=brightness, contrast_std=contrast, saturation_mean=saturation,
            brightness_dev=brightness_dev, contrast_dev=contrast_dev, saturation_dev=saturation_dev,
            sustained_frames=self._sustained_frames, triggered=triggered,
        )
        self._frame_index += 1
        return result

    def reset_baseline_to_current(self, frame_bgr: np.ndarray) -> None:

        brightness, contrast, saturation = self._measure(frame_bgr)
        self._baseline_brightness = brightness
        self._baseline_contrast = contrast
        self._baseline_saturation = saturation
        self._deviant_since = None
        self._sustained_frames = 0
