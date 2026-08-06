import argparse
import csv
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.make_lens_cover_clip import _textured_frame, _covered_frame

def _defocused_frame(rng, size):
    return cv2.GaussianBlur(_textured_frame(rng, size), (31, 31), 0)

FRAME_GENERATORS = {
    "none": _textured_frame,
    "occlusion": _covered_frame,
    "defocus": _defocused_frame,
}

def _write_clip(out_path: Path, frame_fn, seed: int, seconds: float = 1.0, fps: int = 10, size=(320, 240)):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(out_path), fourcc, fps, size)
    for _ in range(int(seconds * fps)):
        writer.write(frame_fn(rng, size))
    writer.release()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", default="data/cnn_manifest.csv")
    args = parser.parse_args()

    manifest_path = Path(args.manifest)
    root = manifest_path.resolve().parent.parent

    with open(manifest_path, newline="") as f:
        rows = list(csv.DictReader(f))

    for i, row in enumerate(rows):
        clip_path = root / row["clip_path"]
        frame_fn = FRAME_GENERATORS[row["tamper_type"]]
        _write_clip(clip_path, frame_fn, seed=1000 + i)

    print(f"Wrote {len(rows)} synthetic clips referenced by {args.manifest}")

if __name__ == "__main__":
    main()
