from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO))

from detection.feature_vector import FEATURE_NAMES, LABEL_TO_IDX, IDX_TO_LABEL

def main():
    parser = argparse.ArgumentParser(description="Train XGBoost tamper classifier")
    parser.add_argument("--features", default=str(_REPO / "data" / "features.csv"),
                        help="Path to features CSV (from extract_features.py or generate_synthetic_features.py)")
    parser.add_argument("--out", default=str(_REPO / "models" / "tamperguard_classifier.ubj"))
    parser.add_argument("--n-estimators", type=int, default=100)
    parser.add_argument("--max-depth", type=int, default=6)
    parser.add_argument("--test-size", type=float, default=0.20)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    csv_path = Path(args.features)
    if not csv_path.exists():
        print(f"ERROR: {csv_path} not found.")
        print("  Generate synthetic data: python scripts/generate_synthetic_features.py")
        print("  Extract from real clips:  python scripts/extract_features.py")
        sys.exit(1)

    import xgboost as xgb
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import classification_report

    print(f"Loading {csv_path}...")
    df = pd.read_csv(csv_path)
    print(f"  {len(df)} rows, {df['label'].nunique()} classes")
    print(f"  Class distribution:\n{df['label'].value_counts().to_string()}")

    n_before = len(df)
    df = df[df["label"].isin(LABEL_TO_IDX)].copy()
    if len(df) < n_before:
        print(f"  Dropped {n_before - len(df)} NORMAL rows (not a tamper class).")

    X = df[FEATURE_NAMES].values.astype(np.float32)
    y_raw = df["label"].values

    y = np.array([LABEL_TO_IDX[lbl] for lbl in y_raw], dtype=np.int32)
    class_names = [IDX_TO_LABEL[i] for i in range(len(LABEL_TO_IDX))]
    print(f"\nLabel encoding: {LABEL_TO_IDX}")

    X_train, X_test, y_train, y_test = train_test_split(
        X, y,
        test_size=args.test_size,
        stratify=y,
        random_state=args.seed,
    )
    print(f"\nTrain: {len(X_train)}, Test: {len(X_test)}")

    from sklearn.utils.class_weight import compute_sample_weight
    sample_weights = compute_sample_weight("balanced", y_train)

    model = xgb.XGBClassifier(
        n_estimators=args.n_estimators,
        max_depth=args.max_depth,
        random_state=args.seed,
        n_jobs=-1,
        eval_metric="mlogloss",
        num_class=len(LABEL_TO_IDX),
    )

    print("\nTraining...")
    model.fit(
        X_train, y_train,
        sample_weight=sample_weights,
        eval_set=[(X_test, y_test)],
        verbose=False,
    )

    y_pred = model.predict(X_test)
    print("\nClassification report:")
    print(classification_report(y_test, y_pred, target_names=class_names))

    fi = sorted(zip(FEATURE_NAMES, model.feature_importances_), key=lambda x: -x[1])
    print("\nTop-5 features by importance:")
    for name, imp in fi[:5]:
        print(f"  {name}: {imp:.4f}")

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    model.save_model(str(out_path))
    print(f"\n✓ Model saved to {out_path}")
    print("Next: python scripts/compile_tl2cgen.py")

if __name__ == "__main__":
    main()
