import argparse
import csv
import random
from pathlib import Path

VIDEO_EXTS = {".mp4", ".avi", ".mov", ".mkv"}

FOLDER_LABEL_MAP = {
    "occlusion": ("tamper", "occlusion"),
    "covered": ("tamper", "occlusion"),
    "defocus": ("tamper", "defocus"),
    "defocused": ("tamper", "defocus"),
    "defocussed": ("tamper", "defocus"),
    "blur": ("tamper", "defocus"),
    "reposition": ("tamper", "reposition"),
    "moved": ("tamper", "reposition"),
    "normal": ("no_tamper", "none"),
    "no_tamper": ("no_tamper", "none"),
    "clean": ("no_tamper", "none"),
}

def infer_label(video_path: Path):
    for part in video_path.parts:
        key = part.lower()
        if key in FOLDER_LABEL_MAP:
            return FOLDER_LABEL_MAP[key]
    return ("unknown", "unknown")

def find_clips(root: Path):
    return sorted(p for p in root.rglob("*") if p.suffix.lower() in VIDEO_EXTS)

def assign_splits(rows, eval_fraction: float, seed: int = 7):
    rng = random.Random(seed)
    shuffled = rows[:]
    rng.shuffle(shuffled)
    n_eval = int(len(shuffled) * eval_fraction)
    eval_set = set(id(r) for r in shuffled[:n_eval])
    for r in rows:
        r["split"] = "evaluation" if id(r) in eval_set else "tuning"
    return rows

def write_manifest(rows, out_path: Path, append: bool):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    mode = "a" if append and out_path.exists() else "w"
    write_header = not (append and out_path.exists())

    if append and out_path.exists():
        with open(out_path, newline="") as f:
            existing = list(csv.DictReader(f))
        existing_by_path = {r["clip_path"]: r["split"] for r in existing}
        conflicts = [
            r["clip_path"] for r in rows
            if r["clip_path"] in existing_by_path
            and existing_by_path[r["clip_path"]] != r["split"]
        ]
        if conflicts:
            raise SystemExit(
                "Refusing to write: the following clip(s) would end up in "
                "BOTH tuning and evaluation across separate runs of this "
                "script — that invalidates #57's held-out metrics per the "
                "Bible's explicit warning:\n  " + "\n  ".join(conflicts) +
                "\nDelete the stale row(s) from the manifest or re-run with "
                "a consistent --seed/--eval-fraction instead."
            )

    with open(out_path, mode, newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["clip_path", "label", "subtype", "split"])
        if write_header:
            writer.writeheader()
        writer.writerows(rows)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--auto-from-dirs", help="root dir to scan and label via folder-name mapping")
    parser.add_argument("--interactive", help="root dir to scan and label via manual y/n/subtype prompts")
    parser.add_argument("--out", default="data/labels/clip_manifest.csv")
    parser.add_argument("--eval-fraction", type=float, default=0.2, help="fraction held out for evaluation, never used for tuning")
    parser.add_argument("--append", action="store_true", help="append to an existing manifest instead of overwriting")
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    rows = []

    if args.auto_from_dirs:
        root = Path(args.auto_from_dirs)
        for clip in find_clips(root):
            label, subtype = infer_label(clip)
            rows.append({"clip_path": str(clip), "label": label, "subtype": subtype})

    if args.interactive:
        root = Path(args.interactive)
        for clip in find_clips(root):
            print(f"\n{clip}")
            label = input("  label [tamper/no_tamper]: ").strip() or "unknown"
            subtype = input("  subtype [occlusion/defocus/reposition/none]: ").strip() or "unknown"
            rows.append({"clip_path": str(clip), "label": label, "subtype": subtype})

    if not rows:
        raise SystemExit("No clips labeled. Pass --auto-from-dirs and/or --interactive with a real directory.")

    rows = assign_splits(rows, args.eval_fraction, seed=args.seed)
    write_manifest(rows, Path(args.out), append=args.append)

    n_tamper = sum(1 for r in rows if r["label"] == "tamper")
    n_eval = sum(1 for r in rows if r["split"] == "evaluation")
    print(f"Labeled {len(rows)} clips -> {args.out}")
    print(f"  tamper: {n_tamper}, no_tamper/other: {len(rows) - n_tamper}")
    print(f"  tuning: {len(rows) - n_eval}, evaluation (held out): {n_eval}")

if __name__ == "__main__":
    main()
