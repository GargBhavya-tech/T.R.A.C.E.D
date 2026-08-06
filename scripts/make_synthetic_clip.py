import argparse

import cv2
import numpy as np

def make_clip(out_path: str, seconds: int, fps: int = 20, size=(640, 480)):
    w, h = size
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(out_path, fourcc, fps, (w, h))

    n_frames = seconds * fps
    rng = np.random.default_rng(42)

    for i in range(n_frames):
        frame = rng.integers(0, 30, (h, w, 3), dtype=np.uint8)
        cx = int((i / n_frames) * (w - 60)) + 30
        cy = h // 2
        cv2.rectangle(frame, (cx - 30, cy - 30), (cx + 30, cy + 30), (0, 200, 255), -1)
        writer.write(frame)

    writer.release()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="data/sample.mp4")
    parser.add_argument("--seconds", type=int, default=5)
    parser.add_argument("--fps", type=int, default=20)
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    args = parser.parse_args()

    make_clip(args.out, args.seconds, args.fps, size=(args.width, args.height))
    print(f"Wrote synthetic clip to {args.out}")
