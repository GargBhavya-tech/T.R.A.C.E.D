from dataclasses import dataclass
from typing import Optional

import numpy as np

from detection.background_model import BackgroundModel, ForegroundResult
from detection.zone_mask import ZoneSet

@dataclass
class MaskedForegroundResult(ForegroundResult):
    ignored_pixel_count: int = 0

class ZonedBackgroundModel:

    def __init__(self, background_model: BackgroundModel, zone_set: Optional[ZoneSet] = None):
        self.background_model = background_model
        self.zone_set = zone_set if zone_set is not None else ZoneSet(node_id=background_model.node_id)
        self._cached_ignore_mask: Optional[np.ndarray] = None
        self._cached_shape = None

    def _ignore_mask_for(self, shape) -> np.ndarray:

        if self._cached_ignore_mask is None or self._cached_shape != shape:
            self._cached_ignore_mask = self.zone_set.to_mask(shape)
            self._cached_shape = shape
        return self._cached_ignore_mask

    def apply(self, image: np.ndarray) -> MaskedForegroundResult:
        raw = self.background_model.apply(image)
        ignore_mask = self._ignore_mask_for(image.shape)

        masked = np.where(ignore_mask == 255, 0, raw.mask).astype(np.uint8)
        ignored_pixel_count = int(np.count_nonzero(ignore_mask))
        valid_pixel_count = masked.size - ignored_pixel_count
        ratio = float(np.count_nonzero(masked)) / valid_pixel_count if valid_pixel_count > 0 else 0.0

        return MaskedForegroundResult(
            node_id=raw.node_id,
            frame_index=raw.frame_index,
            mask=masked,
            foreground_ratio=ratio,
            ignored_pixel_count=ignored_pixel_count,
        )

    def get_background_image(self):
        return self.background_model.get_background_image()
