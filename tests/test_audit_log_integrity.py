import csv
import os
import tempfile

from state.audit_log import AuditLog

def test_verify_true_on_untouched_log():
    with tempfile.TemporaryDirectory() as tmp:
        log_path = os.path.join(tmp, "audit.csv")
        log = AuditLog(log_path)
        log.append("node_A", "ALERT", "hash1")
        log.append("node_A", "RESOLVED", "hash1")
        log.append("node_B", "MAINTENANCE_TICKET", "hash2")

        assert log.verify() is True

def test_verify_false_after_manual_edit_of_past_entry():

    with tempfile.TemporaryDirectory() as tmp:
        log_path = os.path.join(tmp, "audit.csv")
        log = AuditLog(log_path)
        log.append("node_A", "ALERT", "hash1")
        log.append("node_A", "RESOLVED", "hash1")
        log.append("node_B", "MAINTENANCE_TICKET", "hash2")

        assert log.verify() is True

        rows = log.read_all()
        rows[0]["node_id"] = "node_TAMPERED"
        with open(log_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=AuditLog._FIELDS)
            writer.writeheader()
            writer.writerows(rows)

        assert log.verify() is False

if __name__ == "__main__":
    test_verify_true_on_untouched_log()
    test_verify_false_after_manual_edit_of_past_entry()
    print("ticket #43 checks passed")
