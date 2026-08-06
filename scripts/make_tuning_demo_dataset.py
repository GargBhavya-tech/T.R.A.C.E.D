import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.make_lens_cover_clip import _textured_frame, _covered_frame
from scripts.prepare_labeled_subset import find_clips, infer_label, assign_splits, write_manifest

def _write_clip(frames_fn, out_path: Path, n_frames: int, rng, fps=15, size=(320, 240)):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(out_path), fourcc, fps, size)
    for _ in range(n_frames):
        writer.write(frames_fn(rng, size))
    writer.release()

def _defocused_frame(rng, size):
    return cv2.GaussianBlur(_textured_frame(rng, size), (31, 31), 0)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", default="data/raw/tuning_demo")
    parser.add_argument("--manifest-out", default="data/labels/tuning_demo_manifest.csv")
    parser.add_argument("--n-per-class", type=int, default=6)
    parser.add_argument("--eval-fraction", type=float, default=0.34)
    parser.add_argument("--seconds-per-clip", type=float, default=2.0)
    parser.add_argument("--fps", type=int, default=15)
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    n_frames = int(args.seconds_per_clip * args.fps)

    classes = {
        "occlusion": _covered_frame,
        "defocus": _defocused_frame,
        "normal": _textured_frame,
    }

    CLASS_SEED_BASE = {"occlusion": 1000, "defocus": 2000, "normal": 3000}

    for class_name, frame_fn in classes.items():
        for i in range(args.n_per_class):
            rng = np.random.default_rng(CLASS_SEED_BASE[class_name] + i)
            clip_path = out_dir / class_name / f"clip_{i}.mp4"
            _write_clip(frame_fn, clip_path, n_frames, rng, fps=args.fps)

    print(f"Wrote {args.n_per_class * len(classes)} synthetic clips to {out_dir}")

    rows = []
    for clip in find_clips(out_dir):
        label, subtype = infer_label(clip)
        rows.append({"clip_path": str(clip), "label": label, "subtype": subtype})
    rows = assign_splits(rows, args.eval_fraction, seed=99)
    write_manifest(rows, Path(args.manifest_out), append=False)

    print(f"Wrote manifest to {args.manifest_out} ({len(rows)} rows)")

if __name__ == "__main__":
    main()
