from detection.adjacency import AdjacencyConfig
from detection.escalation import escalate
from detection.node_correlation import match_events
from detection.node_map_data import build_node_map
from detection.shared_infra_check import HeartbeatMonitor
from state.security_alert import SecurityAlert

TEST_NODES = [
    {"node_id": "A", "adjacent_zone": "cluster_1"},
    {"node_id": "B", "adjacent_zone": "cluster_1"},
    {"node_id": "C", "adjacent_zone": "cluster_2"},
]

def test_coordinated_scenario_reflected_in_map_data():
    adjacency = AdjacencyConfig(nodes=TEST_NODES)
    alerts = [
        SecurityAlert(node_id="A", tamper_type="occlusion", timestamp=1000.0),
        SecurityAlert(node_id="B", tamper_type="occlusion", timestamp=1002.0),
    ]
    matches = match_events(alerts, adjacency, time_window_s=15.0)

    monitor = HeartbeatMonitor()
    monitor.set_status("A", power_ok=True, network_ok=True)
    monitor.set_status("B", power_ok=True, network_ok=True)

    results = [escalate(m, monitor) for m in matches]

    all_ids = adjacency.all_node_ids()
    node_map = build_node_map(all_ids, results)

    assert len(node_map.edges) == 1
    edge = node_map.edges[0]
    assert {edge.node_a, edge.node_b} == {"A", "B"}
    assert edge.status == "COORDINATED_SABOTAGE"

    assert node_map.nodes["A"].status == "COORDINATED_SABOTAGE"
    assert node_map.nodes["B"].status == "COORDINATED_SABOTAGE"

    assert node_map.nodes["C"].status == "NORMAL"

    d = node_map.to_dict()
    assert len(d["nodes"]) == 3
    assert len(d["edges"]) == 1

if __name__ == "__main__":
    test_coordinated_scenario_reflected_in_map_data()
    print("ticket #36 checks passed")
