from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from detection.quadrant_edr import QuadrantEDRResult

LOCALIZED = "LOCALIZED"
UNIFORM = "UNIFORM"
AMBIGUOUS = "AMBIGUOUS"

LOCALIZED_DROP_THRESHOLD: float = 0.30

INTACT_QUADRANT_THRESHOLD: float = 0.10

UNIFORM_MARGIN: float = 0.15

@dataclass(frozen=True)
class PrecedenceDecision:

    decision: str
    leading_label: str
    secondary_label: Optional[str]
    alert_note: str

def apply_precedence_rule(
    quadrant_result: QuadrantEDRResult,
    layer2_label: Optional[str],
    fssm_label: Optional[str],
    localized_drop_threshold: float = LOCALIZED_DROP_THRESHOLD,
    intact_quadrant_threshold: float = INTACT_QUADRANT_THRESHOLD,
    uniform_margin: float = UNIFORM_MARGIN,
) -> PrecedenceDecision:

    drops = quadrant_result.quadrant_drops

    if not drops:

        return _make_decision(
            AMBIGUOUS, layer2_label, fssm_label,
            note=_ambiguous_note(layer2_label, fssm_label),
        )

    max_drop = quadrant_result.max_drop
    min_drop = quadrant_result.min_drop

    has_heavily_dropped = any(d > localized_drop_threshold for d in drops)
    has_intact = any(d < intact_quadrant_threshold for d in drops)
    if has_heavily_dropped and has_intact:
        leading = layer2_label or "occlusion"
        return _make_decision(
            LOCALIZED, leading, None,
            note=leading,
        )

    spread = round(max_drop - min_drop, 10)
    if spread <= uniform_margin:
        leading = fssm_label or "settings_change"
        return _make_decision(
            UNIFORM, leading, None,
            note=leading,
        )

    return _make_decision(
        AMBIGUOUS, layer2_label or "occlusion", fssm_label,
        note=_ambiguous_note(layer2_label, fssm_label),
    )

def _make_decision(
    decision: str,
    leading_label: str,
    secondary_label: Optional[str],
    note: str,
) -> PrecedenceDecision:
    return PrecedenceDecision(
        decision=decision,
        leading_label=leading_label,
        secondary_label=secondary_label,
        alert_note=note,
    )

def _ambiguous_note(layer2_label: Optional[str], fssm_label: Optional[str]) -> str:

    l2 = layer2_label or "tamper"
    fs = fssm_label or "settings change"
    return f"{l2} detected; {fs} also present"
