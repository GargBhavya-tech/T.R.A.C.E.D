from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Protocol

import requests

@dataclass(frozen=True)
class TamperAlert:
    node_id: str
    tamper_type: str
    severity: str
    evidence_hash: str

def format_sms_body(alert: TamperAlert) -> str:

    return (
        f"TAMPER ALERT [{alert.severity}] node={alert.node_id} "
        f"type={alert.tamper_type} hash={alert.evidence_hash[:10]}"
    )

class SMSProvider(Protocol):
    def send(self, to_number: str, body: str) -> dict: ...

class Fast2SMSProvider:

    API_URL = "https://www.fast2sms.com/dev/bulkV2"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.environ.get("FAST2SMS_API_KEY")
        if not self.api_key:
            raise ValueError("FAST2SMS_API_KEY not set (env var or constructor arg)")

    def send(self, to_number: str, body: str) -> dict:
        resp = requests.post(
            self.API_URL,
            headers={"authorization": self.api_key},
            data={"route": "q", "message": body, "language": "english", "flash": 0, "numbers": to_number},
            timeout=10,
        )
        resp.raise_for_status()
        return resp.json()

class GreenAPIProvider:
    def __init__(self, id_instance: str | None = None, api_token_instance: str | None = None):
        self.id_instance = id_instance or os.environ.get("GREEN_API_INSTANCE_ID")
        self.api_token_instance = api_token_instance or os.environ.get("GREEN_API_TOKEN")
        if not all([self.id_instance, self.api_token_instance]):
            raise ValueError("Green API credentials not fully set (id_instance/api_token_instance)")
            
    def send(self, to_number: str, body: str) -> dict:
        url = f"https://7103.api.greenapi.com/waInstance{self.id_instance}/sendMessage/{self.api_token_instance}"
        payload = {
            "chatId": f"{to_number}@c.us",
            "message": body
        }
        resp = requests.post(url, json=payload, timeout=10)
        resp.raise_for_status()
        return resp.json()

class CompositeProvider:
    def __init__(self, providers: list[SMSProvider]):
        self.providers = providers

    def send(self, to_number: str, body: str) -> dict:
        results = {}
        for p in self.providers:
            try:
                results[p.__class__.__name__] = p.send(to_number, body)
            except Exception as e:
                results[p.__class__.__name__] = {"error": str(e)}
        return results

def send_sms_alert(provider: SMSProvider, to_number: str, alert: TamperAlert) -> dict:

    body = format_sms_body(alert)
    return provider.send(to_number, body)
