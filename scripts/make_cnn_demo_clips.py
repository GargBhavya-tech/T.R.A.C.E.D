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

SYNTHETIC_CLIPS = [
    {"tamper_type": "none",      "split": "tuning", "n": 6},
    {"tamper_type": "none",      "split": "eval",   "n": 2},
    {"tamper_type": "occlusion", "split": "tuning", "n": 6},
    {"tamper_type": "occlusion", "split": "eval",   "n": 2},
    {"tamper_type": "defocus",   "split": "tuning", "n": 6},
    {"tamper_type": "defocus",   "split": "eval",   "n": 2},
]

CSV_FIELDS = ["clip_path", "label", "tamper_type", "split", "source"]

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
    parser.add_argument("--clips-dir", default="data/synthetic_clips")
    args = parser.parse_args()

    manifest_path = Path(args.manifest)
    clips_dir = Path(args.clips_dir)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    clips_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    clip_index = 0
    for spec in SYNTHETIC_CLIPS:
        tamper_type = spec["tamper_type"]
        split = spec["split"]
        label = "no_tamper" if tamper_type == "none" else "tamper"
        frame_fn = FRAME_GENERATORS[tamper_type]
        for _ in range(spec["n"]):
            filename = f"clip_{clip_index:03d}.mp4"
            rel_path = clips_dir / filename
            _write_clip(rel_path, frame_fn, seed=1000 + clip_index)
            rows.append({
                "clip_path": str(rel_path),
                "label": label,
                "tamper_type": tamper_type,
                "split": split,
                "source": "synthetic",
            })
            clip_index += 1

    with open(manifest_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} synthetic clips -> {manifest_path}")

if __name__ == "__main__":
    main()
