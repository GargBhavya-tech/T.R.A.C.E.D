import threading
from dataclasses import dataclass, field

@dataclass
class SensitivityConfig:

    edr_threshold: float = 0.2540
    laplacian_threshold: float = 7731.07
    histogram_confirm_threshold: float = 0.70

    image_settings_dev_threshold: float = 0.30
    image_settings_confirm_seconds: float = 4.0

    fssm_dev_threshold: float = 0.20
    fssm_cv_stable_threshold: float = 0.15
    fssm_hist_shape_threshold: float = 0.75
    fssm_confirm_seconds: float = 5.0

    precedence_localized_drop: float = 0.30
    precedence_intact_threshold: float = 0.10
    precedence_uniform_margin: float = 0.15

    fov_match_ratio_threshold: float = 0.40
    fov_dist_ratio_low: float = 0.70
    fov_dist_ratio_high: float = 1.40
    fov_confirm_seconds: float = 4.0

    darkness_threshold: float = 30.0 / 255.0

    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False, compare=False)

    def set_edr_threshold(self, value: float) -> None:
        with self._lock:
            self.edr_threshold = value

    def set_laplacian_threshold(self, value: float) -> None:
        with self._lock:
            self.laplacian_threshold = value

    def set_histogram_confirm_threshold(self, value: float) -> None:
        with self._lock:
            self.histogram_confirm_threshold = value

    def set_image_settings_dev_threshold(self, value: float) -> None:
        with self._lock:
            self.image_settings_dev_threshold = value

    def set_image_settings_confirm_seconds(self, value: float) -> None:
        with self._lock:
            self.image_settings_confirm_seconds = value

    def set_fssm_dev_threshold(self, value: float) -> None:
        with self._lock:
            self.fssm_dev_threshold = value

    def set_fssm_cv_stable_threshold(self, value: float) -> None:
        with self._lock:
            self.fssm_cv_stable_threshold = value

    def set_fssm_hist_shape_threshold(self, value: float) -> None:
        with self._lock:
            self.fssm_hist_shape_threshold = value

    def set_fssm_confirm_seconds(self, value: float) -> None:
        with self._lock:
            self.fssm_confirm_seconds = value

    def set_precedence_localized_drop(self, value: float) -> None:
        with self._lock:
            self.precedence_localized_drop = value

    def set_precedence_intact_threshold(self, value: float) -> None:
        with self._lock:
            self.precedence_intact_threshold = value

    def set_precedence_uniform_margin(self, value: float) -> None:
        with self._lock:
            self.precedence_uniform_margin = value

    def set_fov_match_ratio_threshold(self, value: float) -> None:
        with self._lock:
            self.fov_match_ratio_threshold = value

    def set_fov_dist_ratio_low(self, value: float) -> None:
        with self._lock:
            self.fov_dist_ratio_low = value

    def set_fov_dist_ratio_high(self, value: float) -> None:
        with self._lock:
            self.fov_dist_ratio_high = value

    def set_fov_confirm_seconds(self, value: float) -> None:
        with self._lock:
            self.fov_confirm_seconds = value

    def set_darkness_threshold(self, value: float) -> None:
        with self._lock:
            self.darkness_threshold = max(0.0, min(1.0, value))

    def snapshot(self) -> dict:

        with self._lock:
            return {
                "edr_threshold": self.edr_threshold,
                "laplacian_threshold": self.laplacian_threshold,
                "histogram_confirm_threshold": self.histogram_confirm_threshold,
                "image_settings_dev_threshold": self.image_settings_dev_threshold,
                "image_settings_confirm_seconds": self.image_settings_confirm_seconds,
                "fssm_dev_threshold": self.fssm_dev_threshold,
                "fssm_cv_stable_threshold": self.fssm_cv_stable_threshold,
                "fssm_hist_shape_threshold": self.fssm_hist_shape_threshold,
                "fssm_confirm_seconds": self.fssm_confirm_seconds,
                "precedence_localized_drop": self.precedence_localized_drop,
                "precedence_intact_threshold": self.precedence_intact_threshold,
                "precedence_uniform_margin": self.precedence_uniform_margin,
                "fov_match_ratio_threshold": self.fov_match_ratio_threshold,
                "fov_dist_ratio_low": self.fov_dist_ratio_low,
                "fov_dist_ratio_high": self.fov_dist_ratio_high,
                "fov_confirm_seconds": self.fov_confirm_seconds,
                "darkness_threshold": self.darkness_threshold,
            }
