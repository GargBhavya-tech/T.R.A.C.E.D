from __future__ import annotations

from dataclasses import dataclass

from detection.adjacency import AdjacencyConfig
from state.security_alert import SecurityAlert

COMPATIBLE_TYPE_GROUPS = [
    {"occlusion"},
    {"defocus"},
    {"reposition"},
]

def _compatible(type_a: str, type_b: str) -> bool:
    return any(type_a in g and type_b in g for g in COMPATIBLE_TYPE_GROUPS)

@dataclass(frozen=True)
class MatchedPair:
    alert_a: SecurityAlert
    alert_b: SecurityAlert

def match_events(
    alerts: list[SecurityAlert],
    adjacency: AdjacencyConfig,
    time_window_s: float = 15.0,
) -> list[MatchedPair]:

    matches = []
    for i in range(len(alerts)):
        for j in range(i + 1, len(alerts)):
            a, b = alerts[i], alerts[j]
            if a.node_id == b.node_id:
                continue
            if not adjacency.is_adjacent(a.node_id, b.node_id):
                continue
            if not _compatible(a.tamper_type, b.tamper_type):
                continue
            if abs(a.timestamp - b.timestamp) > time_window_s:
                continue
            matches.append(MatchedPair(alert_a=a, alert_b=b))
    return matches
