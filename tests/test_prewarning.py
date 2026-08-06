import csv
import os
import tempfile

from detection.prewarning import PreWarningLogger

def test_flag_raised_and_logged_above_threshold():
    with tempfile.TemporaryDirectory() as tmp:
        log_path = os.path.join(tmp, "prewarning_log.csv")
        logger = PreWarningLogger(log_path, score_threshold=0.4)

        below = logger.check_and_log("node_1", {"score": 0.1, "distance": 0.5, "velocity": 0.0})
        above = logger.check_and_log("node_1", {"score": 0.6, "distance": 0.2, "velocity": 0.3})

        assert below is None
        assert above is not None
        assert above.node_id == "node_1"

        rows = logger.read_all_flags()
        assert len(rows) == 1
        assert float(rows[0]["score"]) == 0.6

def test_every_flag_logged_ready_for_fp_tally():

    with tempfile.TemporaryDirectory() as tmp:
        log_path = os.path.join(tmp, "prewarning_log.csv")
        logger = PreWarningLogger(log_path, score_threshold=0.3)

        scores = [0.5, 0.2, 0.9, 0.35, 0.1, 0.31]
        flags_raised = [
            logger.check_and_log("node_1", {"score": s, "distance": 0.3, "velocity": 0.1})
            for s in scores
        ]
        expected_raised = sum(1 for s in scores if s >= 0.3)

        rows = logger.read_all_flags()
        assert len(rows) == expected_raised
        assert all(f is not None for f in flags_raised if f is not None)
        for row in rows:
            assert row["timestamp"]

if __name__ == "__main__":
    test_flag_raised_and_logged_above_threshold()
    test_every_flag_logged_ready_for_fp_tally()
    print("ticket #30 checks passed")
