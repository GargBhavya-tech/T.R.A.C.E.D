import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

@pytest.fixture(scope="module")
def synthetic_manifest(tmp_path_factory):
    out_dir = tmp_path_factory.mktemp("cli_tuning_demo")
    manifest = out_dir / "manifest.csv"
    subprocess.run(
        [sys.executable, "scripts/make_tuning_demo_dataset.py",
         "--out-dir", str(out_dir / "clips"), "--manifest-out", str(manifest),
         "--n-per-class", "6"],
        cwd=ROOT, check=True,
    )
    return manifest

def test_tune_edr_threshold_cli_runs_and_reports_clean_separation(synthetic_manifest):
    result = subprocess.run(
        [sys.executable, "scripts/tune_edr_threshold.py", "--manifest", str(synthetic_manifest)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    assert "Tuned EDR threshold:" in result.stdout
    tuning_match = re.search(r"Tuning-split metrics.*accuracy['\"]?:\s*([\d.]+)", result.stdout)
    assert tuning_match, f"could not find tuning accuracy in output:\n{result.stdout}"
    assert float(tuning_match.group(1)) == 1.0

    held_out_match = re.search(r"Held-out evaluation-split metrics.*", result.stdout)
    assert held_out_match, f"held-out check did not run:\n{result.stdout}"
    assert "'fp': 0" in held_out_match.group(0) and "'fn': 0" in held_out_match.group(0)

def test_tune_laplacian_threshold_cli_runs_and_reports_clean_separation(synthetic_manifest):
    result = subprocess.run(
        [sys.executable, "scripts/tune_laplacian_threshold.py", "--manifest", str(synthetic_manifest)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    assert "Tuned Laplacian threshold:" in result.stdout
    tuning_match = re.search(r"Tuning-split metrics.*accuracy['\"]?:\s*([\d.]+)", result.stdout)
    assert tuning_match, f"could not find tuning accuracy in output:\n{result.stdout}"
    assert float(tuning_match.group(1)) == 1.0

def test_tune_edr_threshold_cli_errors_clearly_on_missing_manifest(tmp_path):
    result = subprocess.run(
        [sys.executable, "scripts/tune_edr_threshold.py", "--manifest", str(tmp_path / "nope.csv")],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "not found" in (result.stdout + result.stderr).lower() or \
           "no such file" in (result.stdout + result.stderr).lower()

def test_make_tuning_demo_dataset_is_reproducible_across_runs(tmp_path):

    out_a = tmp_path / "a"
    out_b = tmp_path / "b"
    for out_dir in (out_a, out_b):
        subprocess.run(
            [sys.executable, "scripts/make_tuning_demo_dataset.py",
             "--out-dir", str(out_dir / "clips"), "--manifest-out", str(out_dir / "manifest.csv"),
             "--n-per-class", "3"],
            cwd=ROOT, check=True,
        )

    edr_a = subprocess.run(
        [sys.executable, "scripts/tune_edr_threshold.py", "--manifest", str(out_a / "manifest.csv")],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout
    edr_b = subprocess.run(
        [sys.executable, "scripts/tune_edr_threshold.py", "--manifest", str(out_b / "manifest.csv")],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout

    threshold_a = re.search(r"Tuned EDR threshold: ([\d.]+)", edr_a).group(1)
    threshold_b = re.search(r"Tuned EDR threshold: ([\d.]+)", edr_b).group(1)
    assert threshold_a == threshold_b, (
        f"dataset generator is not reproducible across runs: {threshold_a} != {threshold_b}"
    )
