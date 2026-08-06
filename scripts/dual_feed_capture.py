from __future__ import annotations

import argparse
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional, Union

import cv2
import numpy as np

RECONNECT_AFTER_FAILURES = 30
RECONNECT_BACKOFF_S = 2.0

DEFAULT_OUT_DIR = "data/raw/own_clips"
DEFAULT_FPS = 15.0

def _parse_source(source: str) -> Union[int, str]:

    try:
        return int(source)
    except ValueError:
        return source

def open_capture(source: Union[int, str]) -> cv2.VideoCapture:
    backend = cv2.CAP_ANY if isinstance(source, int) else cv2.CAP_FFMPEG
    cap = cv2.VideoCapture(source, backend)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    return cap

@dataclass
class CameraState:

    label: str
    frame: Optional[np.ndarray] = None
    connected: bool = False
    recording: bool = False

class _CameraWorker(threading.Thread):

    def __init__(self, source: Union[int, str], state: CameraState, lock: threading.Lock,
                 out_dir: Path, scenario: str, fps: float, stop_event: threading.Event):
        super().__init__(name=f"camera-{state.label}", daemon=True)
        self.source = source
        self.state = state
        self.lock = lock
        self.out_dir = out_dir
        self.scenario = scenario
        self.fps = fps
        self.stop_event = stop_event
        self._cap = open_capture(source)
        self._writer: Optional[cv2.VideoWriter] = None
        self._was_recording = False

    def _reconnect(self):
        with self.lock:
            self.state.connected = False
        self._cap.release()
        time.sleep(RECONNECT_BACKOFF_S)
        self._cap = open_capture(self.source)

    def _start_writer(self, frame: np.ndarray):
        self.out_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{self.scenario}_{self.state.label}_{timestamp}.mp4"
        path = self.out_dir / filename
        h, w = frame.shape[:2]
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        self._writer = cv2.VideoWriter(str(path), fourcc, self.fps, (w, h))
        print(f"[REC] {self.state.label} -> {path}")

    def _stop_writer(self):
        if self._writer is not None:
            self._writer.release()
            self._writer = None
            print(f"[SAVED] {self.state.label}")

    def run(self):
        if not self._cap.isOpened():
            print(f"[ERROR] {self.state.label}: could not open source={self.source!r}")
            return

        fail_count = 0
        while not self.stop_event.is_set():
            ok, frame = self._cap.read()
            if not ok:
                fail_count += 1
                if fail_count > RECONNECT_AFTER_FAILURES:
                    print(f"[WARN] {self.state.label}: stream dropped, reconnecting...")
                    self._reconnect()
                    fail_count = 0
                continue
            fail_count = 0

            with self.lock:
                self.state.frame = frame
                self.state.connected = True
                recording_now = self.state.recording

            if recording_now and not self._was_recording:
                self._start_writer(frame)
            elif not recording_now and self._was_recording:
                self._stop_writer()
            self._was_recording = recording_now

            if self._writer is not None:
                self._writer.write(frame)

        self._stop_writer()
        self._cap.release()

def _compose_preview(states: list[CameraState], lock: threading.Lock) -> Optional[np.ndarray]:

    with lock:
        frames = [s.frame.copy() if s.frame is not None else None for s in states]
        recordings = [s.recording for s in states]
        connected = [s.connected for s in states]

    if all(f is None for f in frames):
        return None

    target_h = 480
    panes = []
    for s, f, rec, conn in zip(states, frames, recordings, connected):
        if f is None:
            pane = np.zeros((target_h, int(target_h * 4 / 3), 3), dtype=np.uint8)
            cv2.putText(pane, "no signal", (20, target_h // 2), cv2.FONT_HERSHEY_SIMPLEX,
                        0.8, (0, 0, 255), 2)
        else:
            h, w = f.shape[:2]
            scale = target_h / h
            pane = cv2.resize(f, (round(w * scale), target_h), interpolation=cv2.INTER_AREA)
        label = f"{s.label}" + ("" if conn else " [DISCONNECTED]")
        cv2.putText(pane, label, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        if rec:
            cv2.putText(pane, "REC", (10, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
        panes.append(pane)

    return cv2.hconcat(panes)

def run_interactive(states: list[CameraState], lock: threading.Lock, stop_event: threading.Event):
    print("[INFO] Connected. Press 'r' to start/stop recording BOTH cameras, "
          "'1'/'2' to toggle a single camera, 'q' to quit.")
    try:
        while True:
            preview = _compose_preview(states, lock)
            if preview is not None:
                cv2.imshow("TamperGuard dual-feed capture", preview)

            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            if key == ord("r"):
                with lock:
                    both_on = all(s.recording for s in states)
                    for s in states:
                        s.recording = not both_on
            if key == ord("1") and len(states) >= 1:
                with lock:
                    states[0].recording = not states[0].recording
            if key == ord("2") and len(states) >= 2:
                with lock:
                    states[1].recording = not states[1].recording
    except cv2.error as e:
        print(f"[ERROR] no display available for preview ({e}). "
              "Re-run with --headless --duration <seconds> instead.")
    finally:
        stop_event.set()
        cv2.destroyAllWindows()

def run_headless(states: list[CameraState], lock: threading.Lock, stop_event: threading.Event,
                  duration: float):
    print(f"[INFO] headless mode — recording both cameras for {duration:.1f}s")
    with lock:
        for s in states:
            s.recording = True
    time.sleep(duration)
    with lock:
        for s in states:
            s.recording = False

    time.sleep(0.5)
    stop_event.set()

def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source1", required=True, help="camera 1: webcam index, RTSP URL, or file path")
    parser.add_argument("--source2", required=True, help="camera 2: webcam index, RTSP URL, or file path")
    parser.add_argument("--label1", default="cam1", help="filename/preview label for camera 1")
    parser.add_argument("--label2", default="cam2", help="filename/preview label for camera 2")
    parser.add_argument("--scenario", default="clip",
                         help="tag prepended to both output filenames, e.g. "
                              "brightness_up / occlusion_major / fov_zoom_in (Bible §14.1)")
    parser.add_argument("--out-dir", default=DEFAULT_OUT_DIR)
    parser.add_argument("--fps", type=float, default=DEFAULT_FPS)
    parser.add_argument("--headless", action="store_true",
                         help="no preview window; record both cameras for --duration seconds and exit")
    parser.add_argument("--duration", type=float, default=20.0, help="headless mode only")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    lock = threading.Lock()
    stop_event = threading.Event()

    state1 = CameraState(label=args.label1)
    state2 = CameraState(label=args.label2)
    states = [state1, state2]

    worker1 = _CameraWorker(_parse_source(args.source1), state1, lock, out_dir, args.scenario, args.fps, stop_event)
    worker2 = _CameraWorker(_parse_source(args.source2), state2, lock, out_dir, args.scenario, args.fps, stop_event)
    worker1.start()
    worker2.start()

    if args.headless:
        run_headless(states, lock, stop_event, args.duration)
    else:
        run_interactive(states, lock, stop_event)

    worker1.join(timeout=5.0)
    worker2.join(timeout=5.0)

if __name__ == "__main__":
    main()
