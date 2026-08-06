import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.make_lens_cover_clip import _textured_frame

def make_clip(out_path: str, before_seconds: float, after_seconds: float,
              fps: int = 20, size=(640, 480), seed: int = 31, brightness_shift: int = 90):
    w, h = size
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(out_path, fourcc, fps, (w, h))
    rng = np.random.default_rng(seed)

    n_before = int(before_seconds * fps)
    n_after = int(after_seconds * fps)

    for _ in range(n_before):
        writer.write(_textured_frame(rng, size))
    for _ in range(n_after):
        frame = _textured_frame(rng, size)
        brightened = np.clip(frame.astype(np.int16) + brightness_shift, 0, 255).astype(np.uint8)
        writer.write(brightened)

    writer.release()
    return {"n_before": n_before, "n_after": n_after, "fps": fps, "brightness_shift": brightness_shift}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="data/lighting_change.mp4")
    parser.add_argument("--before-seconds", type=float, default=4.0)
    parser.add_argument("--after-seconds", type=float, default=4.0)
    parser.add_argument("--fps", type=int, default=20)
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    parser.add_argument("--brightness-shift", type=int, default=90)
    args = parser.parse_args()

    info = make_clip(args.out, args.before_seconds, args.after_seconds,
                      fps=args.fps, size=(args.width, args.height),
                      brightness_shift=args.brightness_shift)
    print(f"Wrote {args.out}: {info}")
