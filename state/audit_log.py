from __future__ import annotations

import csv
import hashlib
import os
import threading
import time
from dataclasses import dataclass

GENESIS_HASH = "0" * 64

def _row_hash(prev_chain_hash: str, timestamp: float, node_id: str, transition: str, evidence_hash: str) -> str:
    payload = f"{prev_chain_hash}|{timestamp}|{node_id}|{transition}|{evidence_hash}"
    return hashlib.sha256(payload.encode()).hexdigest()

@dataclass(frozen=True)
class AuditEntry:
    timestamp: float
    node_id: str
    transition: str
    evidence_hash: str = ""
    chain_hash: str = ""

class AuditLog:
    _FIELDS = ["timestamp", "node_id", "transition", "evidence_hash", "chain_hash"]

    def __init__(self, log_path: str):
        self.log_path = log_path
        self._lock = threading.Lock()
        self._last_hash: str = GENESIS_HASH
        os.makedirs(os.path.dirname(log_path) or ".", exist_ok=True)
        if not os.path.exists(log_path):
            with open(log_path, "w", newline="") as f:
                csv.writer(f).writerow(self._FIELDS)
        else:
            existing = self._read_safe()
            if existing:
                self._last_hash = existing[-1]["chain_hash"]

    def _read_safe(self) -> list[dict]:
        try:
            with open(self.log_path, newline="") as f:
                return [r for r in csv.DictReader(f) if r.get("chain_hash")]
        except (OSError, csv.Error):
            return []

    def append(self, node_id: str, transition: str, evidence_hash: str = "") -> AuditEntry:

        with self._lock:
            prev_chain_hash = self._last_hash
            timestamp = time.time()
            chain_hash = _row_hash(prev_chain_hash, timestamp, node_id, transition, evidence_hash)
            entry = AuditEntry(
                timestamp=timestamp, node_id=node_id, transition=transition,
                evidence_hash=evidence_hash, chain_hash=chain_hash,
            )
            with open(self.log_path, "a", newline="") as f:
                csv.writer(f).writerow(
                    [entry.timestamp, entry.node_id, entry.transition, entry.evidence_hash, entry.chain_hash]
                )
            self._last_hash = chain_hash
            return entry

    def read_all(self) -> list[dict]:
        return self._read_safe()

    def verify(self) -> bool:

        rows = self._read_safe()
        prev_chain_hash = GENESIS_HASH
        for row in rows:
            expected = _row_hash(
                prev_chain_hash,
                float(row["timestamp"]),
                row["node_id"],
                row["transition"],
                row["evidence_hash"],
            )
            if expected != row["chain_hash"]:
                return False
            prev_chain_hash = row["chain_hash"]
        return True
