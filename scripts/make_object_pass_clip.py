import argparse

import cv2
import numpy as np

def make_clip(
    out_path: str,
    warmup_seconds: float,
    object_seconds: float,
    recovery_seconds: float,
    fps: int = 20,
    size=(640, 480),
    seed: int = 42,
):
    w, h = size
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(out_path, fourcc, fps, (w, h))
    rng = np.random.default_rng(seed)

    n_warmup = int(warmup_seconds * fps)
    n_object = int(object_seconds * fps)
    n_recovery = int(recovery_seconds * fps)

    def background_frame():

        return rng.integers(40, 55, (h, w, 3), dtype=np.uint8)

    for _ in range(n_warmup):
        writer.write(background_frame())

    for i in range(n_object):
        frame = background_frame()
        cx = int((i / max(n_object - 1, 1)) * (w - 80)) + 40
        cy = h // 2
        cv2.rectangle(frame, (cx - 40, cy - 60), (cx + 40, cy + 60), (0, 220, 255), -1)
        writer.write(frame)

    for _ in range(n_recovery):
        writer.write(background_frame())

    writer.release()

    return {"n_warmup": n_warmup, "n_object": n_object, "n_recovery": n_recovery, "fps": fps}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="data/object_pass.mp4")
    parser.add_argument("--warmup-seconds", type=float, default=4.0)
    parser.add_argument("--object-seconds", type=float, default=3.0)
    parser.add_argument("--recovery-seconds", type=float, default=4.0)
    parser.add_argument("--fps", type=int, default=20)
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    args = parser.parse_args()

    info = make_clip(
        args.out, args.warmup_seconds, args.object_seconds, args.recovery_seconds,
        fps=args.fps, size=(args.width, args.height),
    )
    print(f"Wrote {args.out}: {info}")
