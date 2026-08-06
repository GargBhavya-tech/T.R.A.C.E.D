from __future__ import annotations

import argparse
import csv
import sys
import time
from pathlib import Path

import cv2
import numpy as np

_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO))

from detection.calibration import compute_calibration
from detection.feature_vector import FEATURE_NAMES, extract, LABEL_TO_IDX
from detection.sensitivity_config import SensitivityConfig
from detection.tamper_signal_evaluator import TamperSignalEvaluator

CLIP_LABEL_MAP: dict[str, str] = {
    "cover":          "PHYSICAL_OCCLUSION",
    "occlusion":      "PHYSICAL_OCCLUSION",
    "defocus":        "DEFOCUS",
    "defocus_clip":   "DEFOCUS",
    "lighting":       "BRIGHTNESS_CHANGE",
    "brightness":     "BRIGHTNESS_CHANGE",
    "contrast":       "CONTRAST_CHANGE",
    "exposure":       "EXPOSURE_GAMMA_CHANGE",
    "gamma":          "EXPOSURE_GAMMA_CHANGE",
    "fov":            "FOV_ZOOM_CHANGE",
    "zoom":           "FOV_ZOOM_CHANGE",
    "flag":           "PHYSICAL_OCCLUSION",
    "object":         "PHYSICAL_OCCLUSION",
    "state_machine":  "PHYSICAL_OCCLUSION",
    "lens_cover":     "PHYSICAL_OCCLUSION",
    "synthetic":      "PHYSICAL_OCCLUSION",
}

NORMAL_LABEL = "NORMAL"

def _infer_label(clip_path: Path) -> str | None:

    stem = clip_path.stem.lower()
    for prefix, label in CLIP_LABEL_MAP.items():
        if stem.startswith(prefix) or prefix in stem:
            return label
    return None

def _extract_clip(
    clip_path: Path,
    label: str,
    config: SensitivityConfig,
    calibration_frames: int = 30,
) -> list[dict]:

    cap = cv2.VideoCapture(str(clip_path))
    if not cap.isOpened():
        print(f"  SKIP (cannot open): {clip_path.name}")
        return []

    rows = []
    frame_idx = 0
    calibration_snap = None
    evaluator = TamperSignalEvaluator(config)

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        if frame_idx == calibration_frames:
            calibration_snap = compute_calibration(frame)
            evaluator.set_calibration(calibration_snap)

        if frame_idx > calibration_frames:
            evaluation = evaluator.evaluate(frame)
            vec = extract(evaluation)
            row = {"label": label, "clip_name": clip_path.name, "frame_idx": frame_idx}
            for fname, val in zip(FEATURE_NAMES, vec):
                row[fname] = float(val)
            rows.append(row)

        frame_idx += 1

    cap.release()
    print(f"  {clip_path.name}: {len(rows)} frames → label={label}")
    return rows

def main():
    parser = argparse.ArgumentParser(description="Extract XGBoost feature vectors from clips")
    parser.add_argument("--clips-dir", nargs="+", default=[
        str(_REPO / "data" / "raw" / "own_clips"),
        str(_REPO / "data" / "raw" / "real_camera"),
    ])
    parser.add_argument("--out", default=str(_REPO / "data" / "features"))
    parser.add_argument("--calibration-frames", type=int, default=30)
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_csv = out_dir / "features.csv"

    config = SensitivityConfig()
    all_rows: list[dict] = []

    for clips_dir in args.clips_dir:
        d = Path(clips_dir)
        if not d.exists():
            print(f"[skip] {d} does not exist")
            continue
        clips = sorted(d.glob("*.mp4")) + sorted(d.glob("*.avi")) + sorted(d.glob("*.mkv"))
        print(f"\n[{d.name}] Found {len(clips)} clips")
        for clip_path in clips:
            label = _infer_label(clip_path)
            if label is None:
                print(f"  SKIP (no label mapping): {clip_path.name}")
                continue
            rows = _extract_clip(clip_path, label, config, args.calibration_frames)
            all_rows.extend(rows)

    if not all_rows:
        print("\nNo feature vectors extracted. Run the synthetic clip scripts first:")
        print("  python scripts/make_lens_cover_clip.py")
        print("  python scripts/make_defocus_clip.py")
        print("  python scripts/make_lighting_change_clip.py")
        sys.exit(1)

    fieldnames = ["label", "clip_name", "frame_idx"] + FEATURE_NAMES
    with open(out_csv, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_rows)

    from collections import Counter
    counts = Counter(r["label"] for r in all_rows)
    print(f"\n✓ Wrote {len(all_rows)} rows to {out_csv}")
    print("Class distribution:")
    for label, count in sorted(counts.items()):
        print(f"  {label}: {count}")
    print("\nNext: python scripts/train_xgboost.py")

if __name__ == "__main__":
    main()
