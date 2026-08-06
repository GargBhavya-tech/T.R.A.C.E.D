from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Optional

class LiveFrameStore:

    def __init__(self):
        self._lock = threading.Lock()
        self._frames: dict[str, bytes] = {}
        self._frames_overlay: dict[str, bytes] = {}
        self._updated_at: dict[str, float] = {}

    def set(self, node_id: str, jpeg_bytes: bytes, overlay_jpeg_bytes: Optional[bytes] = None):
        with self._lock:
            self._frames[node_id] = jpeg_bytes
            if overlay_jpeg_bytes is not None:
                self._frames_overlay[node_id] = overlay_jpeg_bytes
            self._updated_at[node_id] = time.time()

    def get(self, node_id: str, overlay: bool = False) -> Optional[bytes]:
        with self._lock:
            store = self._frames_overlay if overlay else self._frames
            return store.get(node_id)

    def age_seconds(self, node_id: str) -> Optional[float]:
        with self._lock:
            ts = self._updated_at.get(node_id)
            return None if ts is None else time.time() - ts

class TimelineStore:

    MAX_PER_NODE = 500

    def __init__(self):
        self._lock = threading.Lock()
        self._timelines: dict[str, deque] = {}

    def append(self, node_id: str, transition: dict):
        with self._lock:
            dq = self._timelines.setdefault(node_id, deque(maxlen=self.MAX_PER_NODE))
            dq.append(transition)

    def get(self, node_id: str) -> list[dict]:
        with self._lock:
            return list(self._timelines.get(node_id, []))

    def get_all(self) -> dict[str, list[dict]]:
        with self._lock:
            return {k: list(v) for k, v in self._timelines.items()}

class AlertStore:

    MAX_ALERTS = 500

    def __init__(self):
        self._lock = threading.Lock()
        self._alerts: deque = deque(maxlen=self.MAX_ALERTS)

    def append(self, alert: dict):
        with self._lock:
            self._alerts.append(alert)

    def recent(self, within_seconds: Optional[float] = None) -> list[dict]:
        with self._lock:
            items = list(self._alerts)
        if within_seconds is None:
            return items
        cutoff = time.time() - within_seconds
        return [a for a in items if a["timestamp"] >= cutoff]

    def update_correlation(self, node_id: str, timestamp: float, status: str):

        with self._lock:
            for a in self._alerts:
                if a["node_id"] == node_id and a["timestamp"] == timestamp:
                    a["correlation_status"] = status

class SuppressionStatsStore:

    def __init__(self):
        self._lock = threading.Lock()
        self._stats: dict[str, dict] = {}

    def record(self, node_id: str, ignored_ratio: float, foreground_ratio: float):
        with self._lock:
            s = self._stats.setdefault(node_id, {
                "frames_processed": 0,
                "ignored_ratio_ema": 0.0,
                "foreground_ratio_ema": 0.0,
            })
            s["frames_processed"] += 1
            alpha = 0.05
            s["ignored_ratio_ema"] = (1 - alpha) * s["ignored_ratio_ema"] + alpha * ignored_ratio
            s["foreground_ratio_ema"] = (1 - alpha) * s["foreground_ratio_ema"] + alpha * foreground_ratio

    def get_all(self) -> dict[str, dict]:
        with self._lock:
            return {k: dict(v) for k, v in self._stats.items()}

class SignalHistoryStore:

    MAX_PER_NODE = 300

    def __init__(self):
        self._lock = threading.Lock()
        self._history: dict[str, deque] = {}

    def append(self, node_id: str, point: dict):
        with self._lock:
            dq = self._history.setdefault(node_id, deque(maxlen=self.MAX_PER_NODE))
            dq.append(point)

    def get(self, node_id: str) -> list[dict]:
        with self._lock:
            return list(self._history.get(node_id, []))

class SuppressionCountersStore:

    def __init__(self):
        self._lock = threading.Lock()
        self._counts: dict[str, dict] = {}

    def _get(self, node_id: str) -> dict:
        return self._counts.setdefault(node_id, {
            "debounce_suppressed_count": 0,
            "histogram_guard_suppressed_count": 0,
            "cnn_veto_suppressed_count": 0,
            "frames_processed": 0,
        })

    def record_frame(self, node_id: str):
        with self._lock:
            self._get(node_id)["frames_processed"] += 1

    def record_debounce_suppression(self, node_id: str):
        with self._lock:
            self._get(node_id)["debounce_suppressed_count"] += 1

    def record_histogram_guard_suppression(self, node_id: str):
        with self._lock:
            self._get(node_id)["histogram_guard_suppressed_count"] += 1

    def record_cnn_veto_suppression(self, node_id: str):

        with self._lock:
            self._get(node_id)["cnn_veto_suppressed_count"] += 1

    def get_all(self) -> dict[str, dict]:
        with self._lock:
            return {k: dict(v) for k, v in self._counts.items()}

class NodeStatusStore:

    def __init__(self):
        self._lock = threading.Lock()
        self._status: dict[str, dict] = {}

    def set(self, node_id: str, state: str, online: bool, error: Optional[str] = None,
             last_evidence_capture_at: Optional[float] = None):
        with self._lock:
            prev = self._status.get(node_id, {})
            self._status[node_id] = {
                "node_id": node_id, "state": state, "online": online,
                "error": error, "updated_at": time.time(),
                "last_evidence_capture_at": (
                    last_evidence_capture_at
                    if last_evidence_capture_at is not None
                    else prev.get("last_evidence_capture_at")
                ),
            }

    def get_all(self) -> dict[str, dict]:
        with self._lock:
            return {k: dict(v) for k, v in self._status.items()}

class NodeMapStore:

    def __init__(self):
        self._lock = threading.Lock()
        self._data: dict = {"nodes": [], "edges": []}

    def set(self, data: dict):
        with self._lock:
            self._data = data

    def get(self) -> dict:
        with self._lock:
            return dict(self._data)

class MetricsStore:

    FSSM_LABELS = (
        "BRIGHTNESS_CHANGE",
        "CONTRAST_CHANGE",
        "EXPOSURE_GAMMA_CHANGE",
        "FOV_ZOOM_CHANGE",
        "UNKNOWN_DEVIATION",
    )

    def __init__(self, major_coverage_threshold: float = 0.50):
        self._lock = threading.Lock()
        self.major_coverage_threshold = major_coverage_threshold
        self._reset_state()

    def _reset_state(self):

        self._confusion: dict[str, dict[str, int]] = {}

        self._occlusion = {
            "major": {"TP": 0, "FN": 0},
            "minor": {"TP": 0, "FN": 0},
        }

    def reset(self):

        with self._lock:
            self._reset_state()

    def record_fssm_prediction(
        self,
        predicted_label: Optional[str],
        ground_truth: Optional[str] = None,
    ) -> None:

        pred = predicted_label or "NO_FSSM"
        gt = ground_truth or "unknown"
        with self._lock:
            row = self._confusion.setdefault(pred, {})
            row[gt] = row.get(gt, 0) + 1

    def record_occlusion_event(
        self,
        detected: bool,
        coverage_fraction: float,
    ) -> None:

        severity = (
            "major" if coverage_fraction >= self.major_coverage_threshold else "minor"
        )
        with self._lock:
            bucket = self._occlusion[severity]
            if detected:
                bucket["TP"] += 1
            else:
                bucket["FN"] += 1

    def get_fssm_confusion_matrix(self) -> dict:

        with self._lock:
            return {
                pred: dict(gt_counts)
                for pred, gt_counts in self._confusion.items()
            }

    def get_occlusion_recall(self) -> dict:

        import math
        with self._lock:
            result = {}
            for severity, counts in self._occlusion.items():
                tp, fn = counts["TP"], counts["FN"]
                total = tp + fn
                recall = tp / total if total > 0 else math.nan
                result[severity] = {"TP": tp, "FN": fn, "recall": recall}
            return result

    def snapshot(self) -> dict:

        return {
            "fssm_confusion_matrix": self.get_fssm_confusion_matrix(),
            "occlusion_recall": self.get_occlusion_recall(),
        }

@dataclass
class Stores:
    frames: LiveFrameStore = field(default_factory=LiveFrameStore)
    timelines: TimelineStore = field(default_factory=TimelineStore)
    alerts: AlertStore = field(default_factory=AlertStore)
    suppression: SuppressionStatsStore = field(default_factory=SuppressionStatsStore)
    suppression_counters: SuppressionCountersStore = field(default_factory=SuppressionCountersStore)
    signal_history: SignalHistoryStore = field(default_factory=SignalHistoryStore)
    node_status: NodeStatusStore = field(default_factory=NodeStatusStore)
    node_map: NodeMapStore = field(default_factory=NodeMapStore)
    metrics: MetricsStore = field(default_factory=MetricsStore)
