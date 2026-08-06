import os
import subprocess
import sys
from pathlib import Path

import pytest

from detection.cnn_data_prep import build_dataloaders

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = os.path.join(os.path.dirname(__file__), "..", "data", "cnn_manifest.csv")

@pytest.fixture(scope="module", autouse=True)
def ensure_cnn_demo_clips():

    if not (ROOT / "data" / "synthetic_clips" / "clip_007.mp4").exists():
        subprocess.run(
            [sys.executable, "scripts/make_cnn_demo_clips.py", "--manifest", "data/cnn_manifest.csv"],
            cwd=ROOT, check=True,
        )
    yield

def test_dataloaders_run_end_to_end_with_correct_shapes():
    train_loader, val_loader = build_dataloaders(MANIFEST, batch_size=2)

    assert len(train_loader.dataset) > 0
    assert len(val_loader.dataset) > 0

    batch_x, batch_y = next(iter(train_loader))
    assert batch_x.shape[1:] == (3, 224, 224), f"expected (C,H,W)=(3,224,224), got {batch_x.shape[1:]}"
    assert batch_y.dtype.is_floating_point is False

if __name__ == "__main__":
    test_dataloaders_run_end_to_end_with_correct_shapes()
    print("ticket #37 checks passed")
