from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO))

from detection.feature_vector import FEATURE_NAMES, LABEL_TO_IDX

CLASS_PROFILES: dict[str, list[tuple[float, float]]] = {

    "PHYSICAL_OCCLUSION": [
        (0.75, 0.12),
        (0.72, 0.13),
        (0.74, 0.12),
        (0.73, 0.14),
        (0.65, 0.15),
        (0.55, 0.18),
        (0.60, 0.12),
        (0.20, 0.15),
        (0.10, 0.08),
        (0.50, 0.15),
        (0.30, 0.12),
        (0.10, 0.08),
        (0.70, 0.15),
        (0.65, 0.15),
        (0.05, 0.05),
    ],

    "DEFOCUS": [
        (0.30, 0.12),
        (0.28, 0.13),
        (0.32, 0.12),
        (0.29, 0.13),
        (0.85, 0.08),
        (0.08, 0.06),
        (0.20, 0.10),
        (0.45, 0.18),
        (0.55, 0.15),
        (0.05, 0.05),
        (0.10, 0.08),
        (0.05, 0.05),
        (0.60, 0.18),
        (0.55, 0.18),
        (0.05, 0.05),
    ],

    "BRIGHTNESS_CHANGE": [
        (0.10, 0.08),
        (0.10, 0.09),
        (0.10, 0.08),
        (0.10, 0.08),
        (0.08, 0.06),
        (0.75, 0.12),
        (0.65, 0.12),
        (0.70, 0.15),
        (0.60, 0.15),
        (0.80, 0.10),
        (0.20, 0.10),
        (0.15, 0.10),
        (0.55, 0.18),
        (0.50, 0.18),
        (0.05, 0.05),
    ],

    "CONTRAST_CHANGE": [
        (0.12, 0.08),
        (0.12, 0.09),
        (0.12, 0.08),
        (0.12, 0.08),
        (0.10, 0.07),
        (0.20, 0.12),
        (0.50, 0.15),
        (0.72, 0.14),
        (0.62, 0.14),
        (0.15, 0.10),
        (0.82, 0.10),
        (0.10, 0.08),
        (0.50, 0.18),
        (0.48, 0.18),
        (0.05, 0.05),
    ],

    "EXPOSURE_GAMMA_CHANGE": [
        (0.15, 0.10),
        (0.15, 0.10),
        (0.15, 0.10),
        (0.15, 0.10),
        (0.12, 0.08),
        (0.60, 0.15),
        (0.55, 0.15),
        (0.68, 0.15),
        (0.58, 0.15),
        (0.60, 0.15),
        (0.55, 0.15),
        (0.65, 0.12),
        (0.50, 0.18),
        (0.48, 0.18),
        (0.05, 0.05),
    ],

    "FOV_ZOOM_CHANGE": [
        (0.20, 0.12),
        (0.20, 0.12),
        (0.20, 0.12),
        (0.20, 0.12),
        (0.15, 0.10),
        (0.10, 0.08),
        (0.30, 0.12),
        (0.25, 0.15),
        (0.85, 0.10),
        (0.08, 0.06),
        (0.10, 0.08),
        (0.08, 0.06),
        (0.35, 0.18),
        (0.30, 0.18),
        (0.80, 0.12),
    ],

    "NORMAL": [
        (0.04, 0.04),
        (0.04, 0.04),
        (0.04, 0.04),
        (0.04, 0.04),
        (0.03, 0.03),
        (0.04, 0.04),
        (0.05, 0.04),
        (0.88, 0.06),
        (0.95, 0.04),
        (0.03, 0.03),
        (0.03, 0.03),
        (0.03, 0.03),
        (0.02, 0.02),
        (0.02, 0.02),
        (0.02, 0.02),
    ],
}

def generate_class_samples(
    label: str,
    n: int,
    profile: list[tuple[float, float]],
    rng: np.random.Generator,
) -> pd.DataFrame:

    data = {}
    for i, (feat_name, (mean, std)) in enumerate(zip(FEATURE_NAMES, profile)):
        samples = rng.normal(loc=mean, scale=std, size=n).astype(np.float32)

        samples = np.clip(samples, -1.0, 1.0)
        data[feat_name] = samples
    data["label"] = label
    return pd.DataFrame(data)

def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic XGBoost training data")
    parser.add_argument("--n-per-class", type=int, default=500,
                        help="Samples per class (default 500). Use 1000+ for better model quality.")
    parser.add_argument("--out", default=str(_REPO / "data" / "features.csv"),
                        help="Output CSV path")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    parser.add_argument("--include-normal", action="store_true", default=True,
                        help="Include NORMAL class samples (default: True)")
    args = parser.parse_args()

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    rng = np.random.default_rng(args.seed)
    frames: list[pd.DataFrame] = []

    classes = list(LABEL_TO_IDX.keys())
    if args.include_normal:
        classes = classes + ["NORMAL"]

    print(f"Generating synthetic training data ({args.n_per_class} samples/class)...")
    for label in classes:
        profile = CLASS_PROFILES[label]
        df = generate_class_samples(label, args.n_per_class, profile, rng)
        frames.append(df)
        print(f"  {label}: {len(df)} samples")

    combined = pd.concat(frames, ignore_index=True)

    combined = combined.sample(frac=1.0, random_state=args.seed).reset_index(drop=True)

    combined.to_csv(out_path, index=False)
    total = len(combined)
    print(f"\nSaved {total} total samples → {out_path}")
    print(f"Class distribution:")
    for lbl, cnt in combined["label"].value_counts().items():
        print(f"  {lbl}: {cnt}")

if __name__ == "__main__":
    main()
