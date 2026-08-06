import argparse

import cv2
import numpy as np

def _textured_frame(rng, size):
    w, h = size
    frame = rng.integers(20, 235, (h, w, 3), dtype=np.uint8)

    n_shapes = 25
    for _ in range(n_shapes):
        shape_type = rng.integers(0, 3)
        color = tuple(int(c) for c in rng.integers(0, 255, 3))
        x1, y1 = int(rng.integers(0, w - 40)), int(rng.integers(0, h - 40))
        x2, y2 = x1 + int(rng.integers(20, 120)), y1 + int(rng.integers(20, 120))
        x2, y2 = min(x2, w - 1), min(y2, h - 1)
        if shape_type == 0:
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, -1)
        elif shape_type == 1:
            cv2.line(frame, (x1, y1), (x2, y2), color, 3)
        else:
            radius = int(rng.integers(10, 40))
            cv2.circle(frame, (x1, y1), radius, color, -1)
    return frame

def _covered_frame(rng, size):
    w, h = size

    base = int(rng.integers(60, 90))
    frame = np.full((h, w, 3), base, dtype=np.uint8)
    noise = rng.integers(-3, 4, (h, w, 3))
    frame = np.clip(frame.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    return frame

def make_clip(out_path: str, normal_seconds: float, covered_seconds: float,
              fps: int = 20, size=(640, 480), seed: int = 11):
    w, h = size
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(out_path, fourcc, fps, (w, h))
    rng = np.random.default_rng(seed)

    n_normal = int(normal_seconds * fps)
    n_covered = int(covered_seconds * fps)

    for _ in range(n_normal):
        writer.write(_textured_frame(rng, size))
    for _ in range(n_covered):
        writer.write(_covered_frame(rng, size))

    writer.release()
    return {"n_normal": n_normal, "n_covered": n_covered, "fps": fps}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="data/lens_cover.mp4")
    parser.add_argument("--normal-seconds", type=float, default=4.0)
    parser.add_argument("--covered-seconds", type=float, default=4.0)
    parser.add_argument("--fps", type=int, default=20)
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    args = parser.parse_args()

    info = make_clip(args.out, args.normal_seconds, args.covered_seconds,
                      fps=args.fps, size=(args.width, args.height))
    print(f"Wrote {args.out}: {info}")
