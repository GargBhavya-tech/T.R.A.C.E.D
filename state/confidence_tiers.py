from dataclasses import dataclass
from enum import Enum

class Tier(str, Enum):
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"

@dataclass
class TierInputs:
    edr_triggered: bool
    laplacian_triggered: bool
    histogram_confirmed: bool
    edr_relative_deviation: float
    laplacian_relative_deviation: float

SEVERE_DEVIATION_THRESHOLD = 0.75

AGREEMENT_COUNT_FOR_CRITICAL = 2

def assign_tier(inputs: TierInputs) -> Tier:
    max_deviation = max(inputs.edr_relative_deviation, inputs.laplacian_relative_deviation)
    agreement_count = sum([
        inputs.edr_triggered,
        inputs.laplacian_triggered,
        inputs.histogram_confirmed,
    ])

    if max_deviation >= SEVERE_DEVIATION_THRESHOLD or agreement_count >= AGREEMENT_COUNT_FOR_CRITICAL:
        return Tier.CRITICAL
    return Tier.WARNING
