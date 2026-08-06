from __future__ import annotations

import cv2
import numpy as np
from dataclasses import dataclass

@dataclass(frozen=True)
class ConfirmedEvent:
    node_id: str
    frame: "np.ndarray"
    timestamp: float

class CNNInferenceHook:
    def __init__(self, model):
        # We assume the model is a compiled tf.keras.Model
        self.model = model
        self.inference_count = 0

    def notify_confirmed_event(self, event: ConfirmedEvent) -> dict:
        self.inference_count += 1
        
        # Preprocess the frame for MobileNetV3 (same as during training)
        img = cv2.cvtColor(event.frame, cv2.COLOR_BGR2RGB)
        img = cv2.resize(img, (224, 224))
        
        # Model expects float32 in range [-1, 1] due to MobileNetV3's internal preprocess_input
        # but since we might have applied preprocess_input directly during training, let's use keras tools
        import tensorflow as tf
        img = tf.keras.applications.mobilenet_v3.preprocess_input(img)
        
        # Add batch dimension
        tensor = np.expand_dims(img, axis=0)
        
        # Predict
        probs = self.model.predict(tensor, verbose=0)[0]
        pred_idx = int(np.argmax(probs))
        
        return {
            "node_id": event.node_id,
            "timestamp": event.timestamp,
            "predicted_class_idx": pred_idx,
            "probs": probs.tolist(),
        }
