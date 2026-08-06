from __future__ import annotations

import os
import time
from dataclasses import dataclass

import cv2
import numpy as np

from detection.evidence_hash import hash_frame_file

@dataclass
class EvidenceFrame:
    node_id: str
    timestamp: float
    frame_path: str
    sharpness: float
    sha256: str = ""

class EvidenceCapture:
    def __init__(self, output_dir: str, buffer_size: int = 5):
        self.output_dir = output_dir
        self.buffer_size = buffer_size
        os.makedirs(output_dir, exist_ok=True)
        self._recent_frames: list[np.ndarray] = []

    def observe(self, frame: np.ndarray):

        self._recent_frames.append(frame)
        if len(self._recent_frames) > self.buffer_size:
            self._recent_frames.pop(0)

    @staticmethod
    def _sharpness(frame: np.ndarray) -> float:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
        return float(cv2.Laplacian(gray, cv2.CV_64F).var())

    def capture(self, node_id: str, current_frame: np.ndarray | None = None) -> EvidenceFrame:

        candidates = list(self._recent_frames)
        if current_frame is not None:
            candidates.append(current_frame)

        if not candidates:

            candidates = [np.zeros((240, 320, 3), dtype=np.uint8)]

        best = max(candidates, key=self._sharpness)
        sharpness = self._sharpness(best)

        ts = time.time()
        filename = f"{node_id}_{ts:.3f}.png"
        path = os.path.join(self.output_dir, filename)
        cv2.imwrite(path, best)
        sha256 = hash_frame_file(path)

        return EvidenceFrame(
            node_id=node_id, timestamp=ts, frame_path=path, sharpness=sharpness, sha256=sha256
        )
