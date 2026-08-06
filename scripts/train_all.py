from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

def run(cmd: list[str], step_name: str) -> None:
    print(f"\n{'='*60}")
    print(f"  STEP: {step_name}")
    print(f"{'='*60}")
    print("  $", " ".join(str(c) for c in cmd), "\n")
    result = subprocess.run(cmd)
    if result.returncode != 0:
        print(f"\n✗ '{step_name}' failed (exit code {result.returncode}).")
        print("  Fix the error above, then re-run this step or the full script.")
        sys.exit(result.returncode)
    print(f"\n✓ {step_name} complete.")

def main() -> None:
    parser = argparse.ArgumentParser(
        description="T.R.A.C.E.D one-shot training pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--uhctd-dir",
        required=True,
        metavar="PATH",
        help="Root folder of the UHCTD dataset (contains occlusion/, defocus/, "
             "normal/ etc. sub-directories). Can also be any similarly-structured "
             "dataset folder.",
    )
    parser.add_argument(
        "--eval-fraction", type=float, default=0.20,
        help="Fraction of clips held out as the evaluation split (default: 0.20).",
    )
    parser.add_argument(
        "--xgb-estimators", type=int, default=200,
        help="Number of XGBoost trees (default: 200).",
    )
    parser.add_argument(
        "--cnn-epochs", type=int, default=10,
        help="CNN fine-tuning epochs (default: 10). Use 1 for a quick smoke-test.",
    )
    parser.add_argument(
        "--skip-cnn", action="store_true",
        help="Skip CNN fine-tuning (useful if you only want the XGBoost model).",
    )
    parser.add_argument(
        "--skip-xgb", action="store_true",
        help="Skip XGBoost training (useful if you only want the CNN checkpoint).",
    )
    args = parser.parse_args()

    uhctd = Path(args.uhctd_dir).resolve()
    if not uhctd.exists():
        sys.exit(f"✗ --uhctd-dir '{uhctd}' does not exist.")

    py = sys.executable
    scripts = REPO / "scripts"

    clip_manifest = REPO / "data" / "labels" / "clip_manifest.csv"
    run(
        [py, str(scripts / "prepare_labeled_subset.py"),
         "--auto-from-dirs", str(uhctd),
         "--eval-fraction", str(args.eval_fraction),
         "--out", str(clip_manifest)],
        "Label clips from UHCTD folder names",
    )

    features_csv = REPO / "data" / "features" / "features.csv"
    run(
        [py, str(scripts / "extract_features.py"),
         "--clips-dir", str(uhctd),
         "--manifest", str(clip_manifest),
         "--out", str(REPO / "data" / "features")],
        "Extract feature vectors from clips",
    )

    cnn_manifest = REPO / "data" / "cnn_manifest.csv"
    run(
        [py, str(scripts / "prepare_cnn_manifest.py"),
         "--own-clips-dir", str(uhctd),
         "--eval-fraction", str(args.eval_fraction),
         "--out", str(cnn_manifest)],
        "Build CNN manifest (image/clip list for PyTorch DataLoader)",
    )

    if not args.skip_xgb:
        run(
            [py, str(scripts / "train_xgboost.py"),
             "--features", str(features_csv),
             "--n-estimators", str(args.xgb_estimators),
             "--out", str(REPO / "models" / "tamperguard_classifier.ubj")],
            "Train XGBoost classifier",
        )
    else:
        print("\n  Skipping XGBoost training (--skip-xgb set).")

    if not args.skip_cnn:
        run(
            [py, "-m", "detection.cnn_finetune",
             "--manifest", str(cnn_manifest),
             "--epochs", str(args.cnn_epochs),
             "--checkpoint", str(REPO / "models" / "cnn_checkpoint.pt")],
            "Fine-tune MobileNetV3-Small CNN",
        )
    else:
        print("\n  Skipping CNN fine-tuning (--skip-cnn set).")

    print("\n")
    print("=" * 60)
    print("  ALL STEPS COMPLETE")
    print("=" * 60)
    print(f"  XGBoost model : models/tamperguard_classifier.ubj")
    print(f"  CNN checkpoint: models/cnn_checkpoint.pt")
    print()
    print("  Start the backend with:")
    print("    venv\\Scripts\\uvicorn backend.main:app --reload --port 8000")
    print()
    print("  Start the React dashboard with:")
    print("    cd frontend && npm install && npm run dev")
    print()

if __name__ == "__main__":
    main()
