import argparse

import cv2
import numpy as np

FLAG_BOX = (40, 40, 140, 140)

def make_clip(out_path: str, seconds: float, fps: int = 20, size=(640, 480), seed: int = 7):
    w, h = size
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(out_path, fourcc, fps, (w, h))
    rng = np.random.default_rng(seed)

    n_frames = int(seconds * fps)
    x1, y1, x2, y2 = FLAG_BOX
    warmup_frames = int(1.0 * fps)

    for i in range(n_frames):
        frame = rng.integers(40, 55, (h, w, 3), dtype=np.uint8)
        if i >= warmup_frames:

            sq = 20
            cx = rng.integers(x1 + sq, x2 - sq)
            cy = rng.integers(y1 + sq, y2 - sq)
            cv2.rectangle(frame, (cx - sq // 2, cy - sq // 2), (cx + sq // 2, cy + sq // 2), (0, 220, 255), -1)
        writer.write(frame)

    writer.release()
    return {"n_frames": n_frames, "fps": fps, "flag_box": FLAG_BOX, "warmup_frames": warmup_frames}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="data/flag.mp4")
    parser.add_argument("--seconds", type=float, default=8.0)
    parser.add_argument("--fps", type=int, default=20)
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    args = parser.parse_args()

    info = make_clip(args.out, args.seconds, fps=args.fps, size=(args.width, args.height))
    print(f"Wrote {args.out}: {info}")
