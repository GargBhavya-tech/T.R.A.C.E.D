from __future__ import annotations

from dataclasses import dataclass

@dataclass
class HeartbeatStatus:
    node_id: str
    power_ok: bool
    network_ok: bool

class HeartbeatMonitor:

    def __init__(self):
        self._status: dict[str, HeartbeatStatus] = {}

    def set_status(self, node_id: str, power_ok: bool, network_ok: bool):
        self._status[node_id] = HeartbeatStatus(node_id, power_ok, network_ok)

    def get_status(self, node_id: str) -> HeartbeatStatus | None:

        return self._status.get(node_id)

    def has_status(self, node_id: str) -> bool:
        return node_id in self._status

def shared_cause_ruled_out(node_a: str, node_b: str, monitor: HeartbeatMonitor) -> bool:

    status_a = monitor.get_status(node_a)
    status_b = monitor.get_status(node_b)
    if status_a is None or status_b is None:
        return False
    return status_a.power_ok and status_a.network_ok and status_b.power_ok and status_b.network_ok
