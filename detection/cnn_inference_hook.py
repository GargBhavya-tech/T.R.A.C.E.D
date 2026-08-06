from __future__ import annotations

from dataclasses import dataclass

import torch

@dataclass(frozen=True)
class ConfirmedEvent:
    node_id: str
    frame: "np.ndarray"
    timestamp: float

class CNNInferenceHook:

    def __init__(self, model, preprocess_fn, device: str = "cpu"):
        self.model = model.to(device)
        self.model.eval()
        self.preprocess_fn = preprocess_fn
        self.device = device
        self.inference_count = 0

    def notify_confirmed_event(self, event: ConfirmedEvent) -> dict:
        self.inference_count += 1
        tensor = self.preprocess_fn(event.frame).unsqueeze(0).to(self.device)
        with torch.no_grad():
            logits = self.model(tensor)
            probs = torch.softmax(logits, dim=1).squeeze(0)
            pred_idx = int(probs.argmax().item())
        return {
            "node_id": event.node_id,
            "timestamp": event.timestamp,
            "predicted_class_idx": pred_idx,
            "probs": probs.tolist(),
        }
