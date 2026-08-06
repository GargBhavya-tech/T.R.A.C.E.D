import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from alerting.sms_alerts import (
    Fast2SMSProvider,
    GreenAPIProvider,
    CompositeProvider,
    TamperAlert,
    format_sms_body,
    send_sms_alert,
)

def _alert(**overrides):
    defaults = dict(node_id="node_entrance", tamper_type="image_settings",
                     severity="CRITICAL", evidence_hash="a1b2c3d4e5f6" * 3)
    defaults.update(overrides)
    return TamperAlert(**defaults)

def test_format_sms_body_stays_within_single_sms_segment():
    body = format_sms_body(_alert())
    assert len(body) <= 160
    assert "node_entrance" in body
    assert "image_settings" in body
    assert "CRITICAL" in body

def test_format_sms_body_truncates_evidence_hash_not_full_hash():
    long_hash = "f" * 64
    body = format_sms_body(_alert(evidence_hash=long_hash))
    assert long_hash not in body
    assert long_hash[:10] in body

class _FakeProvider:
    def __init__(self):
        self.calls = []

    def send(self, to_number, body):
        self.calls.append((to_number, body))
        return {"ok": True, "to": to_number}

def test_send_sms_alert_calls_provider_with_formatted_body():
    provider = _FakeProvider()
    result = send_sms_alert(provider, "+919999999999", _alert())
    assert result == {"ok": True, "to": "+919999999999"}
    assert len(provider.calls) == 1
    to_number, body = provider.calls[0]
    assert to_number == "+919999999999"
    assert body == format_sms_body(_alert())

def test_send_sms_alert_propagates_provider_failure():
    class _FailingProvider:
        def send(self, to_number, body):
            raise RuntimeError("provider unreachable")

    with pytest.raises(RuntimeError):
        send_sms_alert(_FailingProvider(), "+919999999999", _alert())

def test_fast2sms_provider_requires_api_key(monkeypatch):
    monkeypatch.delenv("FAST2SMS_API_KEY", raising=False)
    with pytest.raises(ValueError):
        Fast2SMSProvider()

def test_fast2sms_provider_sends_expected_request(monkeypatch):
    captured = {}

    class _FakeResponse:
        def raise_for_status(self): pass
        def json(self): return {"return": True}

    def fake_post(url, headers=None, data=None, json=None, timeout=None):
        captured["url"] = url
        captured["headers"] = headers
        captured["data"] = data
        return _FakeResponse()

    monkeypatch.setattr("alerting.sms_alerts.requests.post", fake_post)
    provider = Fast2SMSProvider(api_key="test-key-123")
    result = provider.send("9999999999", "hello world")

    assert result == {"return": True}
    assert captured["url"] == Fast2SMSProvider.API_URL
    assert captured["headers"]["authorization"] == "test-key-123"
    assert captured["data"]["numbers"] == "9999999999"
    assert captured["data"]["message"] == "hello world"

def test_green_api_provider_requires_credentials(monkeypatch):
    monkeypatch.delenv("GREEN_API_INSTANCE_ID", raising=False)
    monkeypatch.delenv("GREEN_API_TOKEN", raising=False)
    with pytest.raises(ValueError):
        GreenAPIProvider()

def test_green_api_provider_sends_expected_request(monkeypatch):
    captured = {}

    class _FakeResponse:
        def raise_for_status(self): pass
        def json(self): return {"idMessage": "msg123"}

    def fake_post(url, json=None, timeout=None, **kwargs):
        captured["url"] = url
        captured["payload"] = json
        return _FakeResponse()

    monkeypatch.setattr("alerting.sms_alerts.requests.post", fake_post)
    provider = GreenAPIProvider(id_instance="7103123456", api_token_instance="abc123token")
    result = provider.send("919876543210", "tamper alert!")

    assert result == {"idMessage": "msg123"}
    assert "7103123456" in captured["url"]
    assert "abc123token" in captured["url"]
    assert captured["payload"]["chatId"] == "919876543210@c.us"
    assert captured["payload"]["message"] == "tamper alert!"

def test_composite_provider_calls_all_and_collects_results():
    p1 = _FakeProvider()
    p2 = _FakeProvider()
    composite = CompositeProvider([p1, p2])
    results = composite.send("9999999999", "test body")
    assert len(p1.calls) == 1
    assert len(p2.calls) == 1
    assert "_FakeProvider" in results

def test_composite_provider_continues_on_partial_failure():
    class _FailProvider:
        def send(self, to_number, body):
            raise RuntimeError("network down")

    p1 = _FakeProvider()
    composite = CompositeProvider([_FailProvider(), p1])
    results = composite.send("9999999999", "test body")
    assert len(p1.calls) == 1
    assert "error" in results["_FailProvider"]
