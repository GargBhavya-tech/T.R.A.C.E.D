from detection.shared_infra_check import HeartbeatMonitor, shared_cause_ruled_out

def test_healthy_heartbeats_rule_out_shared_cause():
    monitor = HeartbeatMonitor()
    monitor.set_status("A", power_ok=True, network_ok=True)
    monitor.set_status("B", power_ok=True, network_ok=True)
    assert shared_cause_ruled_out("A", "B", monitor) is True

def test_simulated_shared_outage_does_not_rule_out_shared_cause():

    monitor = HeartbeatMonitor()
    monitor.set_status("A", power_ok=False, network_ok=False)
    monitor.set_status("B", power_ok=False, network_ok=False)
    assert shared_cause_ruled_out("A", "B", monitor) is False

def test_one_node_down_still_blocks_ruling_out():
    monitor = HeartbeatMonitor()
    monitor.set_status("A", power_ok=True, network_ok=True)
    monitor.set_status("B", power_ok=True, network_ok=False)
    assert shared_cause_ruled_out("A", "B", monitor) is False

def test_unmonitored_node_does_not_rule_out_shared_cause():

    monitor = HeartbeatMonitor()

    assert shared_cause_ruled_out("unmonitored_A", "unmonitored_B", monitor) is False

    monitor.set_status("known_healthy", power_ok=True, network_ok=True)
    assert shared_cause_ruled_out("known_healthy", "unmonitored_C", monitor) is False

if __name__ == "__main__":
    test_healthy_heartbeats_rule_out_shared_cause()
    test_simulated_shared_outage_does_not_rule_out_shared_cause()
    test_one_node_down_still_blocks_ruling_out()
    test_unmonitored_node_does_not_rule_out_shared_cause()
    print("ticket #34 checks passed")
