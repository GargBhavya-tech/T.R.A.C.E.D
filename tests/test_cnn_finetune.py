import os
import subprocess
import sys
from pathlib import Path

import pytest
import torch

from detection.cnn_finetune import fine_tune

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

def test_training_and_eval_loop_run_without_error():
    model, metrics = fine_tune(MANIFEST, epochs=1, pretrained=False)
    assert model is not None
    assert "accuracy" in metrics
    assert 0.0 <= metrics["accuracy"] <= 1.0
    assert metrics["n"] > 0

def test_build_model_is_mobilenet_v3_small_not_resnet18():

    from detection.cnn_finetune import build_model
    model = build_model(pretrained=False)
    assert type(model).__name__ == "MobileNetV3"
    assert model.classifier[3].out_features == 3

def test_checkpoint_round_trip_preserves_model_behavior(tmp_path):
    from detection.cnn_finetune import build_model, save_checkpoint, load_checkpoint
    model = build_model(pretrained=False)
    model.eval()
    checkpoint_path = str(tmp_path / "checkpoint.pt")
    save_checkpoint(model, checkpoint_path)

    loaded_model, label_map = load_checkpoint(checkpoint_path)
    assert label_map == {"none": 0, "occlusion": 1, "defocus": 2}

    x = torch.randn(1, 3, 224, 224)
    with torch.no_grad():
        out_original = model(x)
        out_loaded = loaded_model(x)
    assert torch.allclose(out_original, out_loaded)

def test_load_checkpoint_rejects_mismatched_label_mapping(tmp_path):
    from detection.cnn_finetune import build_model, load_checkpoint
    model = build_model(num_classes=4, pretrained=False)
    stale_path = str(tmp_path / "stale.pt")
    torch.save({
        "state_dict": model.state_dict(),
        "label_to_idx": {"none": 0, "occlusion": 1, "defocus": 2, "reposition": 3},
        "architecture": "mobilenet_v3_small",
    }, stale_path)

    with pytest.raises(ValueError, match="label_to_idx"):
        load_checkpoint(stale_path)

def test_fine_tune_saves_checkpoint_when_path_given(tmp_path):
    checkpoint_path = str(tmp_path / "checkpoint.pt")
    model, metrics = fine_tune(MANIFEST, epochs=1, pretrained=False, checkpoint_path=checkpoint_path)
    assert Path(checkpoint_path).exists()

    from detection.cnn_finetune import load_checkpoint
    loaded_model, label_map = load_checkpoint(checkpoint_path)
    assert label_map == {"none": 0, "occlusion": 1, "defocus": 2}

if __name__ == "__main__":
    test_training_and_eval_loop_run_without_error()
    print("ticket #38 mechanics check passed (accuracy claim NOT validated here — see docstring)")
