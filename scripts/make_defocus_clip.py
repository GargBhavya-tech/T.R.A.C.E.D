import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.make_lens_cover_clip import _textured_frame

def make_clip(out_path: str, sharp_seconds: float, defocused_seconds: float,
              fps: int = 20, size=(640, 480), seed: int = 23, blur_ksize: int = 31):
    w, h = size
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(out_path, fourcc, fps, (w, h))
    rng = np.random.default_rng(seed)

    n_sharp = int(sharp_seconds * fps)
    n_defocused = int(defocused_seconds * fps)

    for _ in range(n_sharp):
        writer.write(_textured_frame(rng, size))
    for _ in range(n_defocused):
        frame = _textured_frame(rng, size)
        blurred = cv2.GaussianBlur(frame, (blur_ksize, blur_ksize), 0)
        writer.write(blurred)

    writer.release()
    return {"n_sharp": n_sharp, "n_defocused": n_defocused, "fps": fps, "blur_ksize": blur_ksize}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="data/defocus.mp4")
    parser.add_argument("--sharp-seconds", type=float, default=4.0)
    parser.add_argument("--defocused-seconds", type=float, default=4.0)
    parser.add_argument("--fps", type=int, default=20)
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    parser.add_argument("--blur-ksize", type=int, default=31, help="must be odd")
    args = parser.parse_args()

    info = make_clip(args.out, args.sharp_seconds, args.defocused_seconds,
                      fps=args.fps, size=(args.width, args.height), blur_ksize=args.blur_ksize)
    print(f"Wrote {args.out}: {info}")
