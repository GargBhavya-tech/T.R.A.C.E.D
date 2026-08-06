import argparse
import json
import logging
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from capture.node_capture import Frame, NodeCapture

logger = logging.getLogger("tamperguard.orchestrator")

@dataclass
class NodeStats:
    node_id: str
    status: str = "starting"
    frame_count: int = 0
    error: Optional[str] = None
    started_at: Optional[float] = None
    stopped_at: Optional[float] = None

    def measured_fps(self) -> Optional[float]:
        if self.started_at is None:
            return None
        end = self.stopped_at or time.monotonic()
        elapsed = end - self.started_at
        return self.frame_count / elapsed if elapsed > 0 else None

class _NodeWorker(threading.Thread):

    def __init__(self, node_id: str, source, target_fps: float,
                 downscale_height: Optional[int], stop_event: threading.Event,
                 stats: NodeStats, latest_frames: Dict[str, Frame], lock: threading.Lock):
        super().__init__(name=f"node-{node_id}", daemon=True)
        self.node_id = node_id
        self.source = source
        self.target_fps = target_fps
        self.downscale_height = downscale_height
        self.stop_event = stop_event
        self.stats = stats
        self.latest_frames = latest_frames
        self.lock = lock

    def run(self):
        self.stats.started_at = time.monotonic()
        try:
            with NodeCapture(self.node_id, self.source,
                              target_fps=self.target_fps,
                              downscale_height=self.downscale_height) as cap:
                self.stats.status = "running"
                while not self.stop_event.is_set():
                    frame = cap.read()
                    if frame is None:
                        logger.info(f"[{self.node_id}] source exhausted/ended")
                        break
                    self.stats.frame_count += 1
                    with self.lock:
                        self.latest_frames[self.node_id] = frame
        except Exception as exc:

            self.stats.status = "failed"
            self.stats.error = str(exc)
            logger.warning(f"[{self.node_id}] failed: {exc}")
            return
        finally:
            self.stats.stopped_at = time.monotonic()
        if self.stats.status != "failed":
            self.stats.status = "stopped"

class NodeOrchestrator:

    def __init__(self, nodes: List[dict], default_target_fps: float = 4.0,
                 default_downscale_height: Optional[int] = 480):
        self.node_configs = nodes
        self.default_target_fps = default_target_fps
        self.default_downscale_height = default_downscale_height
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._workers: List[_NodeWorker] = []
        self.stats: Dict[str, NodeStats] = {}
        self.latest_frames: Dict[str, Frame] = {}

    @classmethod
    def from_node_config(cls, path: str, **kwargs) -> "NodeOrchestrator":
        data = json.loads(Path(path).read_text())
        return cls(data["nodes"], **kwargs)

    def start(self):
        if self._workers:
            raise RuntimeError("NodeOrchestrator already started")
        for node in self.node_configs:
            node_id = node["node_id"]
            source = node["source"]

            if node.get("source_type") == "webcam" and isinstance(source, str) and source.isdigit():
                source = int(source)

            stats = NodeStats(node_id=node_id)
            self.stats[node_id] = stats
            worker = _NodeWorker(
                node_id=node_id,
                source=source,
                target_fps=node.get("target_fps", self.default_target_fps),
                downscale_height=node.get("downscale_height", self.default_downscale_height),
                stop_event=self._stop_event,
                stats=stats,
                latest_frames=self.latest_frames,
                lock=self._lock,
            )
            self._workers.append(worker)
            worker.start()
        logger.info(f"started {len(self._workers)} node(s)")

    def stop(self, join_timeout: float = 5.0) -> Dict[str, NodeStats]:
        self._stop_event.set()
        for w in self._workers:
            w.join(timeout=join_timeout)
        still_alive = [w.node_id for w in self._workers if w.is_alive()]
        if still_alive:
            logger.warning(f"nodes still alive after join timeout: {still_alive} "
                            f"(likely blocked in a webcam .grab() call)")
        return self.stats

    def running_node_ids(self) -> List[str]:
        return [nid for nid, s in self.stats.items() if s.status == "running"]

    def failed_node_ids(self) -> List[str]:
        return [nid for nid, s in self.stats.items() if s.status == "failed"]

def _run_soak_test(config_path: str, duration_s: float, sample_interval_s: float = 5.0):

    try:
        import psutil
        process = psutil.Process()
        process.cpu_percent(interval=None)
        have_psutil = True
    except ImportError:
        have_psutil = False
        print("[orchestrator] psutil not installed — CPU stability won't be logged")

    orch = NodeOrchestrator.from_node_config(config_path)
    orch.start()

    start = time.monotonic()
    cpu_samples = []
    try:
        while time.monotonic() - start < duration_s:
            time.sleep(sample_interval_s)
            elapsed = time.monotonic() - start
            cpu = process.cpu_percent(interval=None) if have_psutil else None
            if cpu is not None:
                cpu_samples.append(cpu)
            statuses = {nid: s.status for nid, s in orch.stats.items()}
            print(f"[orchestrator] t={elapsed:5.1f}s  statuses={statuses}"
                  + (f"  cpu={cpu:.1f}%" if cpu is not None else ""))
    finally:
        stats = orch.stop()

    print("\n[orchestrator] final report:")
    any_crashed = False
    for node_id, s in stats.items():
        fps = s.measured_fps()
        print(f"  {node_id}: status={s.status} frames={s.frame_count} "
              f"measured_fps={fps:.2f}" if fps else
              f"  {node_id}: status={s.status} frames={s.frame_count}")
        if s.status == "failed":
            any_crashed = True
            print(f"    error: {s.error}")

    if cpu_samples:
        print(f"\n[orchestrator] CPU over run: min={min(cpu_samples):.1f}% "
              f"max={max(cpu_samples):.1f}% avg={sum(cpu_samples)/len(cpu_samples):.1f}%")

        half = len(cpu_samples) // 2
        if half > 0:
            front_avg = sum(cpu_samples[:half]) / half
            back_avg = sum(cpu_samples[half:]) / (len(cpu_samples) - half)
            print(f"[orchestrator] front-half avg={front_avg:.1f}% "
                  f"back-half avg={back_avg:.1f}%"
                  + ("  ⚠ back half >1.5x front half — investigate a climbing trend"
                     if front_avg > 0 and back_avg > front_avg * 1.5 else "  OK"))

    if any_crashed:
        print("\n[orchestrator] FAILED nodes present (may be expected in this "
              "sandbox — e.g. a webcam node with no camera attached).")
    return stats

def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(description=__doc__,
                                      formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", default="data/node_config.json")
    parser.add_argument("--duration", type=float, default=120.0,
                         help="Ticket #8 default: 120s (2 minutes)")
    parser.add_argument("--sample-interval", type=float, default=5.0)
    args = parser.parse_args()
    _run_soak_test(args.config, args.duration, args.sample_interval)

if __name__ == "__main__":
    main()
