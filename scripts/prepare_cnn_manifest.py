import argparse
import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from detection.cnn_data_prep import IMAGE_EXTENSIONS, VIDEO_EXTENSIONS

CSV_FIELDS = ["clip_path", "label", "tamper_type", "split", "source"]

BREMEN_FOLDER_ALIASES = {
    "none": ["normal", "Normal"],
    "defocus": ["blurred", "blur", "Blurred"],
    "occlusion": ["obstructed", "obstruction", "obstructed_lens", "Obstructed"],

}

OWN_CLIPS_FOLDER_MAP = {
    "normal": "none",
    "occlusion": "occlusion",
    "covered": "occlusion",
    "defocus": "defocus",
    "defocussed": "defocus",
}

CLASS_SEED_BASE = {"none": 4000, "occlusion": 5000, "defocus": 6000}

def _find_media_files(folder: Path):
    exts = IMAGE_EXTENSIONS | VIDEO_EXTENSIONS
    return sorted(p for p in folder.rglob("*") if p.suffix.lower() in exts)

def collect_bremen_rows(bremen_dir: Path, eval_fraction: float):
    rows = []
    for tamper_type, aliases in BREMEN_FOLDER_ALIASES.items():
        folder = None
        for alias in aliases:
            candidate = bremen_dir / alias
            if candidate.is_dir():
                folder = candidate
                break
        if folder is None:
            print(f"[prepare_cnn_manifest] WARNING: no folder found for "
                  f"'{tamper_type}' under {bremen_dir} (tried {aliases}) — skipping")
            continue

        files = _find_media_files(folder)
        if not files:
            print(f"[prepare_cnn_manifest] WARNING: {folder} exists but has no image files")
            continue

        rng = np.random.default_rng(CLASS_SEED_BASE[tamper_type])
        indices = rng.permutation(len(files))
        n_eval = max(1, int(len(files) * eval_fraction))
        eval_idx = set(indices[:n_eval].tolist())

        label = "no_tamper" if tamper_type == "none" else "tamper"
        for i, f in enumerate(files):
            split = "eval" if i in eval_idx else "tuning"
            rows.append({
                "clip_path": str(f), "label": label, "tamper_type": tamper_type,
                "split": split, "source": "bremen",
            })
        print(f"[prepare_cnn_manifest] bremen/{folder.name}: {len(files)} files "
              f"({len(files) - n_eval} tuning, {n_eval} eval)")
    return rows

def collect_own_clip_rows(own_dir: Path, is_standalone: bool = False) -> list[dict]:
    rows = []
    for folder_name, tamper_type in OWN_CLIPS_FOLDER_MAP.items():
        sub = own_dir / folder_name
        if not sub.exists():
            continue
        files = [p for p in sub.rglob("*") if p.suffix.lower() in IMAGE_EXTENSIONS | VIDEO_EXTENSIONS]
        if not files:
            continue
        label = "no_tamper" if tamper_type == "none" else "tamper"
        for i, f in enumerate(files):

            split = ("eval" if (i % 5 == 0) else "tuning") if is_standalone else "own_camera_check"
            rows.append({
                "clip_path": str(f), "label": label, "tamper_type": tamper_type,
                "split": split, "source": "own",
            })
        print(f"[prepare_cnn_manifest] own/{folder_name}: {len(files)} files")
    return rows

def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                      formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--bremen-dir", default=None,
                         help="path to the extracted Bremen archive (expects normal/blurred/obstructed subfolders)")
    parser.add_argument("--own-clips-dir", default=None,
                         help="path to your own recorded clips (expects normal/occlusion/defocus subfolders)")
    parser.add_argument("--out", default="data/cnn_manifest.csv")
    parser.add_argument("--eval-fraction", type=float, default=0.15,
                         help="fraction of Bremen images per class held out for eval (default 0.15)")
    args = parser.parse_args()

    if not args.bremen_dir and not args.own_clips_dir:
        raise SystemExit("pass at least one of --bremen-dir or --own-clips-dir")

    rows = []
    if args.bremen_dir:
        rows.extend(collect_bremen_rows(Path(args.bremen_dir), args.eval_fraction))
    if args.own_clips_dir:
        rows.extend(collect_own_clip_rows(Path(args.own_clips_dir), is_standalone=(args.bremen_dir is None)))

    if not rows:
        raise SystemExit("no usable images/clips found under the given directories — check folder names")

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    by_split = {}
    by_class = {}
    for r in rows:
        by_split[r["split"]] = by_split.get(r["split"], 0) + 1
        by_class[r["tamper_type"]] = by_class.get(r["tamper_type"], 0) + 1

    print(f"\n[prepare_cnn_manifest] wrote {len(rows)} rows -> {out_path}")
    print(f"[prepare_cnn_manifest] by split: {by_split}")
    print(f"[prepare_cnn_manifest] by class: {by_class}")
    for tamper_type in ("none", "occlusion", "defocus"):
        if by_class.get(tamper_type, 0) < 30:
            print(f"[prepare_cnn_manifest] WARNING: only {by_class.get(tamper_type, 0)} "
                  f"'{tamper_type}' samples — under the ~100/class rule of thumb for a "
                  f"transfer-learned ResNet18 to learn anything reliable; results may be noisy")

if __name__ == "__main__":
    main()
