from detection.adjacency import AdjacencyConfig
from detection.node_correlation import match_events
from state.security_alert import SecurityAlert

TEST_NODES = [
    {"node_id": "A", "adjacent_zone": "cluster_1"},
    {"node_id": "B", "adjacent_zone": "cluster_1"},
    {"node_id": "C", "adjacent_zone": "cluster_2"},
]

def test_adjacent_same_type_within_window_matches():
    adjacency = AdjacencyConfig(nodes=TEST_NODES)
    alerts = [
        SecurityAlert(node_id="A", tamper_type="occlusion", timestamp=1000.0),
        SecurityAlert(node_id="B", tamper_type="occlusion", timestamp=1005.0),
    ]
    matches = match_events(alerts, adjacency, time_window_s=15.0)
    assert len(matches) == 1
    assert {matches[0].alert_a.node_id, matches[0].alert_b.node_id} == {"A", "B"}

def test_non_adjacent_nodes_never_match():
    adjacency = AdjacencyConfig(nodes=TEST_NODES)
    alerts = [
        SecurityAlert(node_id="A", tamper_type="occlusion", timestamp=1000.0),
        SecurityAlert(node_id="C", tamper_type="occlusion", timestamp=1001.0),
    ]
    matches = match_events(alerts, adjacency, time_window_s=15.0)
    assert matches == []

def test_incompatible_tamper_type_does_not_match():
    adjacency = AdjacencyConfig(nodes=TEST_NODES)
    alerts = [
        SecurityAlert(node_id="A", tamper_type="occlusion", timestamp=1000.0),
        SecurityAlert(node_id="B", tamper_type="defocus", timestamp=1001.0),
    ]
    matches = match_events(alerts, adjacency, time_window_s=15.0)
    assert matches == []

def test_outside_time_window_does_not_match():
    adjacency = AdjacencyConfig(nodes=TEST_NODES)
    alerts = [
        SecurityAlert(node_id="A", tamper_type="occlusion", timestamp=1000.0),
        SecurityAlert(node_id="B", tamper_type="occlusion", timestamp=1100.0),
    ]
    matches = match_events(alerts, adjacency, time_window_s=15.0)
    assert matches == []

if __name__ == "__main__":
    test_adjacent_same_type_within_window_matches()
    test_non_adjacent_nodes_never_match()
    test_incompatible_tamper_type_does_not_match()
    test_outside_time_window_does_not_match()
    print("ticket #33 checks passed")
