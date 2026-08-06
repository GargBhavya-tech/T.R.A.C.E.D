from __future__ import annotations

import cv2
import numpy as np
import torch
import torch.nn.functional as F

class GradCAM:
    def __init__(self, model, target_layer):
        self.model = model
        self.target_layer = target_layer
        self._activations = None
        self._gradients = None
        self._fwd_handle = target_layer.register_forward_hook(self._save_activations)
        self._bwd_handle = target_layer.register_full_backward_hook(self._save_gradients)

    def _save_activations(self, module, input, output):
        self._activations = output.detach()

    def _save_gradients(self, module, grad_input, grad_output):
        self._gradients = grad_output[0].detach()

    def generate(self, input_tensor: torch.Tensor, class_idx: int | None = None) -> np.ndarray:

        self.model.eval()
        input_tensor = input_tensor.clone().requires_grad_(True)

        logits = self.model(input_tensor)
        if class_idx is None:
            class_idx = int(logits.argmax(dim=1).item())

        self.model.zero_grad()
        score = logits[0, class_idx]
        score.backward()

        weights = self._gradients.mean(dim=(2, 3), keepdim=True)
        weighted_activations = (weights * self._activations).sum(dim=1, keepdim=True)
        heatmap = F.relu(weighted_activations).squeeze().cpu().numpy()

        heatmap -= heatmap.min()
        max_val = heatmap.max()
        if max_val > 0:
            heatmap /= max_val
        return heatmap

    def overlay(self, heatmap: np.ndarray, original_frame_bgr: np.ndarray, alpha: float = 0.4) -> np.ndarray:
        h, w = original_frame_bgr.shape[:2]
        resized = cv2.resize(heatmap, (w, h))
        heat_uint8 = np.uint8(255 * resized)
        colored = cv2.applyColorMap(heat_uint8, cv2.COLORMAP_JET)
        return cv2.addWeighted(colored, alpha, original_frame_bgr, 1 - alpha, 0)

    def close(self):
        self._fwd_handle.remove()
        self._bwd_handle.remove()
