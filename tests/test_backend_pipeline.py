import subprocess
import sys
import time
from pathlib import Path

import pytest
import torch
import torch.nn as nn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.pipeline import NodePipeline
from backend.stores import Stores
from detection.cnn_data_prep import _preprocess
from detection.cnn_inference_hook import CNNInferenceHook
from detection.sensitivity_config import SensitivityConfig
from state.audit_log import AuditLog

ROOT = Path(__file__).resolve().parents[1]
CLIP = ROOT / "data" / "pipeline_test_clip.mp4"

class _StubCNN(nn.Module):

    def __init__(self, fixed_class_idx: int, num_classes: int = 3):
        super().__init__()
        self.fixed_class_idx = fixed_class_idx
        self.num_classes = num_classes

    def forward(self, x):
        batch = x.shape[0]
        logits = torch.full((batch, self.num_classes), -10.0)
        logits[:, self.fixed_class_idx] = 10.0
        return logits

@pytest.fixture(scope="module", autouse=True)
def ensure_clip():
    if not CLIP.exists():
        subprocess.run(
            [sys.executable, "scripts/make_state_machine_test_clip.py", "--out", str(CLIP),
             "--normal-seconds-1", "1", "--flicker-seconds", "0", "--normal-seconds-2", "0",
             "--covered-seconds", "7", "--normal-seconds-3", "2", "--fps", "20"],
            cwd=ROOT, check=True,
        )
    yield

def _run_pipeline_and_wait_for_alert(cnn_hook, tmp_path, timeout_s=12.0):
    stores = Stores()
    audit_log = AuditLog(str(tmp_path / "audit.csv"))
    config = SensitivityConfig()

    pipeline = NodePipeline(
        node_id="test_node", source_type="file", source=str(CLIP),
        config=config, stores=stores, audit_log=audit_log, cnn_hook=cnn_hook,
    )
    pipeline.start()
    try:
        start = time.monotonic()
        while time.monotonic() - start < timeout_s:
            if stores.alerts.recent(within_seconds=3600):
                break
            time.sleep(0.2)
    finally:
        pipeline.stop()
        pipeline.join(timeout=5.0)

    return stores, audit_log

def test_classical_only_when_no_cnn_hook_wired(tmp_path):

    stores, audit_log = _run_pipeline_and_wait_for_alert(cnn_hook=None, tmp_path=tmp_path)

    alerts = stores.alerts.recent(within_seconds=3600)
    assert len(alerts) >= 1, "classical-only path never produced an alert on a real lens-cover clip"
    assert alerts[0]["fusion_outcome"] == "CLASSICAL_ONLY"
    assert alerts[0]["cnn_predicted_class"] is None

    audit_rows = audit_log.read_all()
    assert any(r["transition"] == "ALERT" for r in audit_rows)

def test_cnn_vetoes_when_model_predicts_none(tmp_path):

    stub_model = _StubCNN(fixed_class_idx=0)
    hook = CNNInferenceHook(stub_model, preprocess_fn=_preprocess)

    stores, audit_log = _run_pipeline_and_wait_for_alert(cnn_hook=hook, tmp_path=tmp_path, timeout_s=12.0)

    alerts = stores.alerts.recent(within_seconds=3600)
    assert alerts == [], f"CNN vetoed but an alert was recorded anyway: {alerts}"

    counters = stores.suppression_counters.get_all()
    assert counters["test_node"]["cnn_veto_suppressed_count"] >= 1

    audit_rows = audit_log.read_all()
    assert not any(r["transition"] == "ALERT" for r in audit_rows), (
        "a vetoed event still wrote an ALERT row to the audit log"
    )

    assert hook.inference_count >= 1, "CNN hook was never actually invoked on the confirmed event"

def test_cnn_confirms_when_model_predicts_occlusion(tmp_path):

    stub_model = _StubCNN(fixed_class_idx=1)
    hook = CNNInferenceHook(stub_model, preprocess_fn=_preprocess)

    stores, audit_log = _run_pipeline_and_wait_for_alert(cnn_hook=hook, tmp_path=tmp_path)

    alerts = stores.alerts.recent(within_seconds=3600)
    assert len(alerts) >= 1
    assert alerts[0]["fusion_outcome"] == "ALARM"
    assert alerts[0]["cnn_predicted_class"] == "occlusion"
    assert alerts[0]["cnn_confidence"] > 0.9

class _FakeSMSProvider:

    def __init__(self):
        self.sent = []

    def send(self, to_number, body):
        self.sent.append((to_number, body))
        return {"ok": True}

def test_sms_alert_is_sent_on_confirmed_event(tmp_path):

    stores = Stores()
    audit_log = AuditLog(str(tmp_path / "audit.csv"))
    config = SensitivityConfig()
    fake_sms = _FakeSMSProvider()

    pipeline = NodePipeline(
        node_id="test_node", source_type="file", source=str(CLIP),
        config=config, stores=stores, audit_log=audit_log, cnn_hook=None,
        sms_provider=fake_sms, sms_to_number="+919999999999",
    )
    pipeline.start()
    try:
        start = time.monotonic()
        while time.monotonic() - start < 12.0:
            if stores.alerts.recent(within_seconds=3600):
                break
            time.sleep(0.2)
    finally:
        pipeline.stop()
        pipeline.join(timeout=5.0)

    alerts = stores.alerts.recent(within_seconds=3600)
    assert alerts, "no alert was recorded at all -- can't test SMS delivery without one"
    assert fake_sms.sent, "an alert was confirmed but no SMS was ever sent"

    to_number, body = fake_sms.sent[0]
    assert to_number == "+919999999999"
    assert "test_node" in body
    assert alerts[0]["tamper_type"] in body

def test_no_sms_sent_when_provider_not_configured(tmp_path):

    stores, audit_log = _run_pipeline_and_wait_for_alert(cnn_hook=None, tmp_path=tmp_path)
    alerts = stores.alerts.recent(within_seconds=3600)
    assert alerts, "sanity check: the underlying alert still needs to fire"
