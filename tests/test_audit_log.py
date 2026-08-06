import os
import tempfile
import threading

from state.audit_log import AuditLog

def test_scripted_cycle_matches_log_exactly_in_order():

    with tempfile.TemporaryDirectory() as tmp:
        log_path = os.path.join(tmp, "audit.csv")
        log = AuditLog(log_path)

        scripted_sequence = [
            ("node_A", "ALERT", "hash_abc123"),
            ("node_A", "RESOLVED", "hash_abc123"),
            ("node_B", "MAINTENANCE_TICKET", "hash_def456"),
        ]
        for node_id, transition, evidence_hash in scripted_sequence:
            log.append(node_id, transition, evidence_hash)

        rows = log.read_all()
        assert len(rows) == len(scripted_sequence)
        for row, (node_id, transition, evidence_hash) in zip(rows, scripted_sequence):
            assert row["node_id"] == node_id
            assert row["transition"] == transition
            assert row["evidence_hash"] == evidence_hash
            assert row["timestamp"]

if __name__ == "__main__":
    test_scripted_cycle_matches_log_exactly_in_order()
    print("ticket #42 checks passed")

def test_concurrent_appends_from_multiple_nodes_produce_a_valid_chain():

    with tempfile.TemporaryDirectory() as tmp:
        log_path = os.path.join(tmp, "audit_concurrent.csv")
        log = AuditLog(log_path)

        n_threads = 6
        appends_per_thread = 25

        def worker(node_id):
            for i in range(appends_per_thread):
                log.append(node_id, "ALERT", evidence_hash=f"hash_{node_id}_{i}")

        threads = [threading.Thread(target=worker, args=(f"node_{n}",)) for n in range(n_threads)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        rows = log.read_all()
        assert len(rows) == n_threads * appends_per_thread, (
            "a row went missing under concurrent writes — the file-append "
            "itself isn't safe, not just the hash chain"
        )
        assert log.verify() is True, (
            "verify() falsely reported tampering on a log that only ever "
            "saw legitimate concurrent appends — the race condition regressed"
        )
