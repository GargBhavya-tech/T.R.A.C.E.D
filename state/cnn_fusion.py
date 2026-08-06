from dataclasses import dataclass
from enum import Enum
from typing import Optional

class FusionOutcome(str, Enum):
    ALARM = "ALARM"
    CNN_VETOED = "CNN_VETOED"
    CLASSICAL_ONLY = "CLASSICAL_ONLY"

@dataclass(frozen=True)
class FusionResult:
    outcome: FusionOutcome
    cnn_predicted_class: Optional[str] = None
    cnn_confidence: Optional[float] = None

def resolve(cnn_result: Optional[dict], idx_to_label: dict) -> FusionResult:

    if cnn_result is None:
        return FusionResult(outcome=FusionOutcome.CLASSICAL_ONLY)

    pred_idx = cnn_result["predicted_class_idx"]
    pred_label = idx_to_label[pred_idx]
    confidence = cnn_result["probs"][pred_idx]

    if pred_label == "none":
        return FusionResult(
            outcome=FusionOutcome.CNN_VETOED,
            cnn_predicted_class=pred_label,
            cnn_confidence=confidence,
        )
    return FusionResult(
        outcome=FusionOutcome.ALARM,
        cnn_predicted_class=pred_label,
        cnn_confidence=confidence,
    )
