import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.make_lens_cover_clip import _textured_frame, _covered_frame

def make_clip(
    out_path: str,
    normal_seconds_1: float = 6.0,
    flicker_seconds: float = 1.0,
    normal_seconds_2: float = 6.0,
    covered_seconds: float = 8.0,
    normal_seconds_3: float = 8.0,
    fps: int = 20,
    size=(640, 480),
    seed: int = 22,
):
    w, h = size
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(out_path, fourcc, fps, (w, h))
    rng = np.random.default_rng(seed)

    counts = {
        "normal_1": int(normal_seconds_1 * fps),
        "flicker": int(flicker_seconds * fps),
        "normal_2": int(normal_seconds_2 * fps),
        "covered": int(covered_seconds * fps),
        "normal_3": int(normal_seconds_3 * fps),
    }

    for _ in range(counts["normal_1"]):
        writer.write(_textured_frame(rng, size))
    for _ in range(counts["flicker"]):
        writer.write(_covered_frame(rng, size))
    for _ in range(counts["normal_2"]):
        writer.write(_textured_frame(rng, size))
    for _ in range(counts["covered"]):
        writer.write(_covered_frame(rng, size))
    for _ in range(counts["normal_3"]):
        writer.write(_textured_frame(rng, size))

    writer.release()
    counts["fps"] = fps
    return counts

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="data/state_machine_test.mp4")
    parser.add_argument("--normal-seconds-1", type=float, default=6.0)
    parser.add_argument("--flicker-seconds", type=float, default=1.0)
    parser.add_argument("--normal-seconds-2", type=float, default=6.0)
    parser.add_argument("--covered-seconds", type=float, default=8.0)
    parser.add_argument("--normal-seconds-3", type=float, default=8.0)
    parser.add_argument("--fps", type=int, default=20)
    args = parser.parse_args()

    info = make_clip(
        args.out, args.normal_seconds_1, args.flicker_seconds, args.normal_seconds_2,
        args.covered_seconds, args.normal_seconds_3, fps=args.fps,
    )
    print(f"Wrote {args.out}: {info}")
