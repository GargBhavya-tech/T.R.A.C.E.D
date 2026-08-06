from __future__ import annotations

import enum
from dataclasses import dataclass

from detection.node_correlation import MatchedPair
from detection.shared_infra_check import HeartbeatMonitor, shared_cause_ruled_out

class CorrelationStatus(enum.Enum):
    CORRELATED_ANOMALY = "CORRELATED_ANOMALY"
    COORDINATED_SABOTAGE = "COORDINATED_SABOTAGE"

@dataclass(frozen=True)
class EscalationResult:
    matched_pair: MatchedPair
    status: CorrelationStatus

def escalate(matched_pair: MatchedPair, monitor: HeartbeatMonitor) -> EscalationResult:
    ruled_out = shared_cause_ruled_out(
        matched_pair.alert_a.node_id, matched_pair.alert_b.node_id, monitor
    )
    status = (
        CorrelationStatus.COORDINATED_SABOTAGE
        if ruled_out
        else CorrelationStatus.CORRELATED_ANOMALY
    )
    return EscalationResult(matched_pair=matched_pair, status=status)
