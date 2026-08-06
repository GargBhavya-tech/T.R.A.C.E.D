from detection.adjacency import AdjacencyConfig
from detection.escalation import CorrelationStatus, escalate
from detection.node_correlation import match_events
from detection.shared_infra_check import HeartbeatMonitor
from state.security_alert import SecurityAlert

TEST_NODES = [
    {"node_id": "A", "adjacent_zone": "cluster_1"},
    {"node_id": "B", "adjacent_zone": "cluster_1"},
]

def _get_positive_match():
    adjacency = AdjacencyConfig(nodes=TEST_NODES)
    alerts = [
        SecurityAlert(node_id="A", tamper_type="occlusion", timestamp=1000.0),
        SecurityAlert(node_id="B", tamper_type="occlusion", timestamp=1003.0),
    ]
    matches = match_events(alerts, adjacency, time_window_s=15.0)
    assert len(matches) == 1
    return matches[0]

def test_shared_cause_ruled_out_reaches_coordinated_sabotage():
    match = _get_positive_match()
    monitor = HeartbeatMonitor()
    monitor.set_status("A", power_ok=True, network_ok=True)
    monitor.set_status("B", power_ok=True, network_ok=True)

    result = escalate(match, monitor)
    assert result.status == CorrelationStatus.COORDINATED_SABOTAGE

def test_shared_cause_present_stays_correlated_anomaly():
    match = _get_positive_match()
    monitor = HeartbeatMonitor()
    monitor.set_status("A", power_ok=False, network_ok=False)
    monitor.set_status("B", power_ok=False, network_ok=False)

    result = escalate(match, monitor)
    assert result.status == CorrelationStatus.CORRELATED_ANOMALY

if __name__ == "__main__":
    test_shared_cause_ruled_out_reaches_coordinated_sabotage()
    test_shared_cause_present_stays_correlated_anomaly()
    print("ticket #35 checks passed")
