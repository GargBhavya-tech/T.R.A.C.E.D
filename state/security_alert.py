from __future__ import annotations

from dataclasses import dataclass

@dataclass(frozen=True)
class SecurityAlert:
    node_id: str
    tamper_type: str

    timestamp: float

def infer_tamper_type_from_evaluation(evaluation) -> str:

    if evaluation.edr_triggered:
        return "occlusion"
    if evaluation.laplacian_triggered:
        return "defocus"
    if evaluation.settings_triggered:

        return getattr(evaluation, "fssm_label", None) or "image_settings"
    raise ValueError("evaluation was not triggered -- no tamper_type to infer")
