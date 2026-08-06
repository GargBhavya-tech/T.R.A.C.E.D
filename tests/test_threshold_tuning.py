import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from detection.threshold_tuning import (
    ClipSummary, sweep_best_threshold, evaluate_threshold, load_manifest_rows,
)
from detection.edr import compute_edr
from detection.laplacian import compute_laplacian_variance

ROOT = Path(__file__).resolve().parents[1]

def test_sweep_finds_perfect_threshold_on_cleanly_separated_data():
    summaries = [
        ClipSummary("tamper_a.mp4", True, "tuning", mean_signal=0.05),
        ClipSummary("tamper_b.mp4", True, "tuning", mean_signal=0.08),
        ClipSummary("normal_a.mp4", False, "tuning", mean_signal=0.60),
        ClipSummary("normal_b.mp4", False, "tuning", mean_signal=0.75),
    ]
    threshold, metrics = sweep_best_threshold(summaries)
    assert 0.08 < threshold < 0.60
    assert metrics["accuracy"] == 1.0
    assert metrics == {"tp": 2, "fp": 0, "tn": 2, "fn": 0, "accuracy": 1.0}

def test_sweep_handles_imperfect_separation_sensibly():

    summaries = [
        ClipSummary("tamper_a.mp4", True, "tuning", mean_signal=0.05),
        ClipSummary("tamper_b.mp4", True, "tuning", mean_signal=0.65),
        ClipSummary("normal_a.mp4", False, "tuning", mean_signal=0.60),
        ClipSummary("normal_b.mp4", False, "tuning", mean_signal=0.75),
    ]
    threshold, metrics = sweep_best_threshold(summaries)

    assert metrics["accuracy"] >= 0.75

def test_evaluate_threshold_on_held_out_data():
    held_out = [
        ClipSummary("t.mp4", True, "evaluation", mean_signal=0.05),
        ClipSummary("n.mp4", False, "evaluation", mean_signal=0.80),
    ]
    metrics = evaluate_threshold(held_out, threshold=0.4)
    assert metrics == {"tp": 1, "fp": 0, "tn": 1, "fn": 0}

def test_load_manifest_rows_filters_to_relevant_subtype(tmp_path):
    manifest = tmp_path / "manifest.csv"
    manifest.write_text(
        "clip_path,label,subtype,split\n"
        "a.mp4,tamper,occlusion,tuning\n"
        "b.mp4,tamper,defocus,tuning\n"
        "c.mp4,no_tamper,none,tuning\n"
    )
    rows = load_manifest_rows(str(manifest), tamper_subtypes={"occlusion"})
    paths = {r["clip_path"] for r in rows}

    assert paths == {"a.mp4", "c.mp4"}

def test_sweep_raises_on_insufficient_distinct_values():
    summaries = [
        ClipSummary("a.mp4", True, "tuning", mean_signal=0.5),
        ClipSummary("b.mp4", False, "tuning", mean_signal=0.5),
    ]
    with pytest.raises(ValueError):
        sweep_best_threshold(summaries)

@pytest.fixture(scope="module")
def synthetic_tuning_dataset(tmp_path_factory):

    out_dir = tmp_path_factory.mktemp("tuning_demo")
    manifest = out_dir / "manifest.csv"
    subprocess.run(
        [sys.executable, "scripts/make_tuning_demo_dataset.py",
         "--out-dir", str(out_dir / "clips"), "--manifest-out", str(manifest),
         "--n-per-class", "6"],
        cwd=ROOT, check=True,
    )
    return manifest

def test_edr_tuning_end_to_end_on_synthetic_dataset(synthetic_tuning_dataset):
    rows = load_manifest_rows(str(synthetic_tuning_dataset), tamper_subtypes={"occlusion"})
    from detection.threshold_tuning import summarize_manifest
    summaries = summarize_manifest(rows, compute_edr)
    tuning = [s for s in summaries if s.split == "tuning"]
    evaluation = [s for s in summaries if s.split == "evaluation"]

    threshold, tuning_metrics = sweep_best_threshold(tuning)
    assert tuning_metrics["accuracy"] == 1.0, "synthetic occlusion vs normal should be cleanly separable"

    held_out_metrics = evaluate_threshold(evaluation, threshold)
    assert held_out_metrics["fp"] == 0 and held_out_metrics["fn"] == 0, (
        f"tuned EDR threshold ({threshold}) misclassified held-out clips: {held_out_metrics}"
    )

def test_laplacian_tuning_end_to_end_on_synthetic_dataset(synthetic_tuning_dataset):
    rows = load_manifest_rows(str(synthetic_tuning_dataset), tamper_subtypes={"defocus"})
    from detection.threshold_tuning import summarize_manifest
    summaries = summarize_manifest(rows, compute_laplacian_variance)
    tuning = [s for s in summaries if s.split == "tuning"]
    evaluation = [s for s in summaries if s.split == "evaluation"]

    threshold, tuning_metrics = sweep_best_threshold(tuning)
    assert tuning_metrics["accuracy"] == 1.0, "synthetic defocus vs normal should be cleanly separable"

    held_out_metrics = evaluate_threshold(evaluation, threshold)
    assert held_out_metrics["fp"] == 0 and held_out_metrics["fn"] == 0, (
        f"tuned Laplacian threshold ({threshold}) misclassified held-out clips: {held_out_metrics}"
    )
