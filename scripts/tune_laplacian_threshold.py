import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from detection.laplacian import compute_laplacian_variance
from detection.threshold_tuning import (
    load_manifest_rows, summarize_manifest, sweep_best_threshold, evaluate_threshold,
)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", default="data/labels/clip_manifest.csv")
    parser.add_argument("--tamper-subtype", default="defocus", help="the #4 subtype label Laplacian is tuned to separate from no_tamper")
    args = parser.parse_args()

    rows = load_manifest_rows(args.manifest, tamper_subtypes={args.tamper_subtype})
    if not rows:
        raise SystemExit(
            f"No '{args.tamper_subtype}'/no_tamper rows found in {args.manifest}. "
            "Run ticket #4 (scripts/prepare_labeled_subset.py) first."
        )

    print(f"Loaded {len(rows)} clips ({args.tamper_subtype} + no_tamper) from {args.manifest}")
    summaries = summarize_manifest(rows, compute_laplacian_variance)

    tuning = [s for s in summaries if s.split == "tuning"]
    evaluation = [s for s in summaries if s.split == "evaluation"]

    if len(tuning) < 2:
        raise SystemExit("Not enough tuning-split clips to sweep a threshold.")

    threshold, tuning_metrics = sweep_best_threshold(tuning)
    print(f"\nTuned Laplacian threshold: {threshold:.2f}")
    print(f"Tuning-split metrics ({len(tuning)} clips): {tuning_metrics}")

    if evaluation:
        held_out_metrics = evaluate_threshold(evaluation, threshold)
        print(f"Held-out evaluation-split metrics ({len(evaluation)} clips): {held_out_metrics}")
    else:
        print("WARNING: no evaluation-split rows found — held-out check skipped.")

    print(
        "\nTo apply: config.set_laplacian_threshold(...) at runtime, or update "
        "detection/sensitivity_config.py's laplacian_threshold default."
    )

if __name__ == "__main__":
    main()
