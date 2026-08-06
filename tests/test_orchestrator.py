import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from capture.orchestrator import NodeOrchestrator

ROOT = Path(__file__).resolve().parents[1]
CLIP_A = ROOT / "data" / "sample.mp4"
CLIP_B = ROOT / "data" / "sample_b.mp4"

@pytest.fixture(scope="module", autouse=True)
def ensure_clips():
    for path in (CLIP_A, CLIP_B):
        if not path.exists():
            subprocess.run(
                [sys.executable, "scripts/make_synthetic_clip.py", "--out", str(path), "--seconds", "10"],
                cwd=ROOT, check=True,
            )
    yield

def test_multiple_file_nodes_run_concurrently_without_crashing():
    nodes = [
        {"node_id": "test_node_a", "source_type": "file", "source": str(CLIP_A),
         "target_fps": 5.0},
        {"node_id": "test_node_b", "source_type": "file", "source": str(CLIP_B),
         "target_fps": 5.0},
    ]
    orch = NodeOrchestrator(nodes)
    orch.start()
    time.sleep(3)
    stats = orch.stop()

    assert set(stats.keys()) == {"test_node_a", "test_node_b"}
    for node_id, s in stats.items():
        assert s.status in ("running", "stopped"), f"{node_id} status={s.status} error={s.error}"
        assert s.frame_count > 0, f"{node_id} produced no frames"

def test_one_failing_node_does_not_stop_others():

    nodes = [
        {"node_id": "test_node_good", "source_type": "file", "source": str(CLIP_A),
         "target_fps": 5.0},
        {"node_id": "test_node_bad", "source_type": "file", "source": "data/does_not_exist.mp4",
         "target_fps": 5.0},
    ]
    orch = NodeOrchestrator(nodes)
    orch.start()
    time.sleep(2)
    stats = orch.stop()

    assert stats["test_node_bad"].status == "failed"
    assert stats["test_node_bad"].error is not None
    assert stats["test_node_good"].status in ("running", "stopped")
    assert stats["test_node_good"].frame_count > 0, (
        "the good node should keep producing frames even though the bad "
        "node failed to open"
    )

def test_from_node_config_loads_real_config_file(tmp_path):
    import json
    config = {
        "nodes": [
            {"node_id": "cfg_node", "source_type": "file", "source": str(CLIP_A),
             "target_fps": 5.0},
        ]
    }
    config_path = tmp_path / "node_config.json"
    config_path.write_text(json.dumps(config))

    orch = NodeOrchestrator.from_node_config(str(config_path))
    orch.start()
    time.sleep(1)
    stats = orch.stop()

    assert stats["cfg_node"].frame_count > 0
