from __future__ import annotations

from dataclasses import dataclass

from telegram import Bot

@dataclass(frozen=True)
class TamperAlert:
    node_id: str
    tamper_type: str
    severity: str
    evidence_hash: str
    frame_path: str

def format_alert_caption(alert: TamperAlert) -> str:
    return (
        f"🚨 TAMPER ALERT — {alert.severity}\n"
        f"Node: {alert.node_id}\n"
        f"Type: {alert.tamper_type}\n"
        f"Evidence hash: {alert.evidence_hash[:16]}…"
    )

async def send_alert(bot: Bot, chat_id: str, alert: TamperAlert):
    caption = format_alert_caption(alert)
    with open(alert.frame_path, "rb") as f:
        message = await bot.send_photo(chat_id=chat_id, photo=f, caption=caption)
    return message

def format_resolved_caption(alert: TamperAlert) -> str:

    return (
        f"✅ TAMPER RESOLVED\n"
        f"Node: {alert.node_id}\n"
        f"Type: {alert.tamper_type}\n"
        f"Evidence hash: {alert.evidence_hash[:16]}…"
    )

async def send_resolved_followup(bot: Bot, chat_id: str, alert: TamperAlert):
    caption = format_resolved_caption(alert)
    return await bot.send_message(chat_id=chat_id, text=caption)
