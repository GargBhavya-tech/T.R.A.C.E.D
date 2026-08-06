import threading
import time
from dataclasses import dataclass
from typing import Optional, Union

import cv2
import numpy as np

DEFAULT_TARGET_FPS = 4.0
DEFAULT_DOWNSCALE_HEIGHT = 480

@dataclass
class Frame:

    node_id: str
    index: int
    image: np.ndarray

class NodeCapture:

    def __init__(
        self,
        node_id: str,
        source: Union[int, str],
        target_fps: float = DEFAULT_TARGET_FPS,
        downscale_height: Optional[int] = DEFAULT_DOWNSCALE_HEIGHT,
    ):
        if not (0 < target_fps <= 30):
            raise ValueError(f"target_fps={target_fps} out of sane range (0, 30]")

        self.node_id = node_id
        self.source = source
        self.target_fps = target_fps
        self.downscale_height = downscale_height

        self._cap = cv2.VideoCapture(source)
        self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        self._frame_index = 0
        self._min_interval = 1.0 / target_fps
        self._last_yield_time: Optional[float] = None

        if not self._cap.isOpened():
            raise RuntimeError(
                f"NodeCapture[{node_id}]: could not open source={source!r}. "
                "If this is a webcam index, confirm a camera is attached "
                "(this dev sandbox has none — test file sources here, "
                "verify webcam sources on your actual demo hardware). "
                "If it's a file path, confirm the file exists."
            )

        native_fps = self.get_native_fps()
        self._skip_count = max(1, round(native_fps / target_fps))

        self.is_network_stream = isinstance(source, str) and (source.startswith("rtsp://") or source.startswith("http://"))
        self._latest_network_frame = None
        self._stop_reader = False
        self._reader_thread = None

        if self.is_network_stream:
            self._reader_thread = threading.Thread(target=self._reader_loop, daemon=True)
            self._reader_thread.start()

    def _reader_loop(self):
        while not self._stop_reader:
            ok, img = self._cap.read()
            if ok:
                self._latest_network_frame = img
            else:
                time.sleep(0.01)

    def is_webcam(self) -> bool:
        return isinstance(self.source, int)

    def _downscale(self, image: np.ndarray) -> np.ndarray:
        if self.downscale_height is None:
            return image
        h, w = image.shape[:2]
        if h <= self.downscale_height:
            return image
        scale = self.downscale_height / h
        new_size = (round(w * scale), self.downscale_height)
        return cv2.resize(image, new_size, interpolation=cv2.INTER_AREA)

    def read(self) -> Optional[Frame]:

        now = time.monotonic()
        if self._last_yield_time is not None:
            wait = self._min_interval - (now - self._last_yield_time)
            if wait > 0:
                time.sleep(wait)

        if self.is_network_stream:

            image = self._latest_network_frame
            if image is None:

                time.sleep(0.1)
                image = self._latest_network_frame
                if image is None:
                    return None
        else:

            for _ in range(self._skip_count - 1):
                if not self._cap.grab():
                    return None

            if not self._cap.grab():
                return None

            ok, image = self._cap.retrieve()
            if not ok or image is None:
                return None

        image = self._downscale(image)
        self._last_yield_time = time.monotonic()
        frame = Frame(node_id=self.node_id, index=self._frame_index, image=image)
        self._frame_index += 1
        return frame

    def get_native_fps(self) -> float:
        fps = self._cap.get(cv2.CAP_PROP_FPS)
        return fps if fps and fps > 0 else 30.0

    def release(self):
        self._stop_reader = True
        if self._reader_thread is not None:
            self._reader_thread.join(timeout=1.0)
        self._cap.release()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.release()
