from dataclasses import dataclass

import cv2
import numpy as np

@dataclass
class ForegroundResult:
    node_id: str
    frame_index: int
    mask: np.ndarray
    foreground_ratio: float

class BackgroundModel:

    def __init__(
        self,
        node_id: str,
        history: int = 500,
        var_threshold: float = 16.0,
        detect_shadows: bool = True,
    ):
        self.node_id = node_id
        self.history = history
        self.var_threshold = var_threshold
        self.detect_shadows = detect_shadows
        self._frame_index = 0
        self._has_learned = False
        self._subtractor = cv2.createBackgroundSubtractorMOG2(
            history=history, varThreshold=var_threshold, detectShadows=detect_shadows
        )

    def apply(self, image: np.ndarray) -> ForegroundResult:
        raw_mask = self._subtractor.apply(image)

        mask = np.where(raw_mask == 255, 255, 0).astype(np.uint8)
        ratio = float(np.count_nonzero(mask)) / mask.size

        result = ForegroundResult(
            node_id=self.node_id,
            frame_index=self._frame_index,
            mask=mask,
            foreground_ratio=ratio,
        )
        self._frame_index += 1
        self._has_learned = True
        return result

    def reset(self) -> None:

        self._subtractor = cv2.createBackgroundSubtractorMOG2(
            history=self.history,
            varThreshold=self.var_threshold,
            detectShadows=self.detect_shadows,
        )
        self._has_learned = False

    def get_background_image(self):

        if not self._has_learned:
            return None
        return self._subtractor.getBackgroundImage()
