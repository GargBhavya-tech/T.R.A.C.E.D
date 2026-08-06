import numpy as np
import torch

from detection.cnn_data_prep import _preprocess
from detection.cnn_finetune import build_model, gradcam_target_layer
from detection.gradcam import GradCAM

def test_gradcam_produces_valid_heatmap_and_overlay():
    model = build_model(pretrained=False)
    cam = GradCAM(model, target_layer=gradcam_target_layer(model))

    frame = np.random.randint(0, 255, (240, 320, 3), dtype=np.uint8)
    tensor = _preprocess(frame).unsqueeze(0)

    heatmap = cam.generate(tensor)
    assert heatmap.ndim == 2
    assert heatmap.min() >= 0.0 and heatmap.max() <= 1.0 + 1e-6

    overlay = cam.overlay(heatmap, frame)
    assert overlay.shape == frame.shape

    cam.close()

if __name__ == "__main__":
    test_gradcam_produces_valid_heatmap_and_overlay()
    print("ticket #40 mechanics check passed (visual-sanity claim NOT validated here — see docstring)")
