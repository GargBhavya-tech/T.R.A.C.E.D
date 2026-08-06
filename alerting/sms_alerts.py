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

class TwilioProvider:

    def __init__(self, account_sid: str | None = None, auth_token: str | None = None,
                 from_number: str | None = None):
        self.account_sid = account_sid or os.environ.get("TWILIO_ACCOUNT_SID")
        self.auth_token = auth_token or os.environ.get("TWILIO_AUTH_TOKEN")
        self.from_number = from_number or os.environ.get("TWILIO_FROM_NUMBER")
        if not all([self.account_sid, self.auth_token, self.from_number]):
            raise ValueError("Twilio credentials not fully set (account_sid/auth_token/from_number)")

    def send(self, to_number: str, body: str) -> dict:
        url = f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Messages.json"
        resp = requests.post(
            url,
            auth=(self.account_sid, self.auth_token),
            data={"From": self.from_number, "To": to_number, "Body": body},
            timeout=10,
        )
        resp.raise_for_status()
        return resp.json()

def send_sms_alert(provider: SMSProvider, to_number: str, alert: TamperAlert) -> dict:

    body = format_sms_body(alert)
    return provider.send(to_number, body)
