import csv
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from detection.cnn_data_prep import build_dataloaders, build_own_camera_check_loader

ROOT = Path(__file__).resolve().parents[1]

def _make_fake_bremen(base: Path, counts: dict, seed: int = 0):
    rng = np.random.default_rng(seed)
    for folder, n in counts.items():
        d = base / folder
        d.mkdir(parents=True, exist_ok=True)
        for i in range(n):
            img = rng.integers(0, 255, (64, 64, 3), dtype=np.uint8)
            cv2.imwrite(str(d / f"img_{i:03d}.jpg"), img)

def _make_fake_own_clips(base: Path, counts: dict, seed: int = 1):
    rng = np.random.default_rng(seed)
    for folder, n in counts.items():
        d = base / folder
        d.mkdir(parents=True, exist_ok=True)
        for i in range(n):
            out = str(d / f"clip_{i}.mp4")
            writer = cv2.VideoWriter(out, cv2.VideoWriter_fourcc(*"mp4v"), 10, (64, 64))
            for _ in range(5):
                writer.write(rng.integers(0, 255, (64, 64, 3), dtype=np.uint8))
            writer.release()

def test_bremen_only_assembles_correct_split_and_classes(tmp_path):
    bremen_dir = tmp_path / "bremen"
    _make_fake_bremen(bremen_dir, {"normal": 20, "blurred": 10, "obstructed": 10})
    out = tmp_path / "manifest.csv"

    subprocess.run(
        [sys.executable, "scripts/prepare_cnn_manifest.py",
         "--bremen-dir", str(bremen_dir), "--out", str(out), "--eval-fraction", "0.2"],
        cwd=ROOT, check=True,
    )

    with open(out, newline="") as f:
        rows = list(csv.DictReader(f))

    assert len(rows) == 40
    assert all(r["source"] == "bremen" for r in rows)
    assert {r["tamper_type"] for r in rows} == {"none", "defocus", "occlusion"}
    assert all(r["split"] in ("tuning", "eval") for r in rows)

    eval_count = sum(1 for r in rows if r["split"] == "eval")
    assert 5 <= eval_count <= 10

def test_own_clips_never_land_in_tuning_or_eval(tmp_path):
    bremen_dir = tmp_path / "bremen"
    own_dir = tmp_path / "own"
    _make_fake_bremen(bremen_dir, {"normal": 10, "blurred": 5, "obstructed": 5})
    _make_fake_own_clips(own_dir, {"normal": 2, "occlusion": 2, "defocus": 1})
    out = tmp_path / "manifest.csv"

    subprocess.run(
        [sys.executable, "scripts/prepare_cnn_manifest.py",
         "--bremen-dir", str(bremen_dir), "--own-clips-dir", str(own_dir), "--out", str(out)],
        cwd=ROOT, check=True,
    )

    with open(out, newline="") as f:
        rows = list(csv.DictReader(f))

    own_rows = [r for r in rows if r["source"] == "own"]
    bremen_rows = [r for r in rows if r["source"] == "bremen"]
    assert len(own_rows) == 5
    assert all(r["split"] == "own_camera_check" for r in own_rows), (
        "own-recorded clips leaked into tuning/eval — this defeats the whole "
        "point of keeping a separate real-camera sanity check"
    )
    assert all(r["split"] in ("tuning", "eval") for r in bremen_rows)

def test_assembled_manifest_loads_through_real_dataloaders(tmp_path):

    bremen_dir = tmp_path / "bremen"
    own_dir = tmp_path / "own"
    _make_fake_bremen(bremen_dir, {"normal": 10, "blurred": 6, "obstructed": 6})
    _make_fake_own_clips(own_dir, {"normal": 2, "occlusion": 2})
    out = tmp_path / "manifest.csv"

    subprocess.run(
        [sys.executable, "scripts/prepare_cnn_manifest.py",
         "--bremen-dir", str(bremen_dir), "--own-clips-dir", str(own_dir), "--out", str(out)],
        cwd=ROOT, check=True,
    )

    train_loader, val_loader = build_dataloaders(str(out), batch_size=4)
    assert len(train_loader.dataset) > 0
    assert len(val_loader.dataset) > 0
    x, y = next(iter(train_loader))
    assert x.shape[1:] == (3, 224, 224)

    own_loader = build_own_camera_check_loader(str(out), batch_size=4)
    assert own_loader is not None
    assert len(own_loader.dataset) == 4
    xo, _ = next(iter(own_loader))
    assert xo.shape[1:] == (3, 224, 224)

def test_missing_bremen_folder_warns_but_does_not_crash(tmp_path, capsys):
    bremen_dir = tmp_path / "bremen"

    _make_fake_bremen(bremen_dir, {"normal": 5})
    out = tmp_path / "manifest.csv"

    result = subprocess.run(
        [sys.executable, "scripts/prepare_cnn_manifest.py",
         "--bremen-dir", str(bremen_dir), "--out", str(out)],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode == 0
    assert "WARNING" in result.stdout
    with open(out, newline="") as f:
        rows = list(csv.DictReader(f))
    assert all(r["tamper_type"] == "none" for r in rows)

def test_no_directories_given_errors_clearly():
    result = subprocess.run(
        [sys.executable, "scripts/prepare_cnn_manifest.py"],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "bremen-dir" in (result.stdout + result.stderr) or "own-clips-dir" in (result.stdout + result.stderr)
