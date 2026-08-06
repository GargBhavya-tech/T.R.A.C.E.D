from __future__ import annotations

import csv
import os
import time
from dataclasses import dataclass

@dataclass
class PreWarningFlag:
    node_id: str
    timestamp: float
    score: float
    distance: float
    velocity: float

class PreWarningLogger:
    def __init__(self, log_path: str, score_threshold: float = 0.4):
        self.log_path = log_path
        self.score_threshold = score_threshold
        self._ensure_log_header()

    def _ensure_log_header(self):
        os.makedirs(os.path.dirname(self.log_path) or ".", exist_ok=True)
        if not os.path.exists(self.log_path):
            with open(self.log_path, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["node_id", "timestamp", "score", "distance", "velocity"])

    def check_and_log(self, node_id: str, heuristic_result: dict) -> PreWarningFlag | None:

        if heuristic_result["score"] < self.score_threshold:
            return None

        flag = PreWarningFlag(
            node_id=node_id,
            timestamp=time.time(),
            score=heuristic_result["score"],
            distance=heuristic_result["distance"],
            velocity=heuristic_result["velocity"],
        )
        with open(self.log_path, "a", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([flag.node_id, flag.timestamp, flag.score, flag.distance, flag.velocity])
        return flag

    def read_all_flags(self) -> list[dict]:
        with open(self.log_path, newline="") as f:
            return list(csv.DictReader(f))
