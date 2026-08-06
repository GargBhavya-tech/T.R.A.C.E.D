import asyncio
import os
import tempfile
from unittest.mock import AsyncMock

import numpy as np
import cv2

from alerting.telegram_alerts import TamperAlert, send_alert, send_resolved_followup, format_alert_caption

def _make_alert(tmp_dir: str) -> TamperAlert:
    frame_path = os.path.join(tmp_dir, "evidence.jpg")
    cv2.imwrite(frame_path, np.zeros((100, 100, 3), dtype=np.uint8))
    return TamperAlert(
        node_id="node_A",
        tamper_type="occlusion",
        severity="CRITICAL",
        evidence_hash="a" * 64,
        frame_path=frame_path,
    )

def test_alert_contains_all_required_fields():
    with tempfile.TemporaryDirectory() as tmp:
        alert = _make_alert(tmp)
        caption = format_alert_caption(alert)
        assert "node_A" in caption
        assert "occlusion" in caption
        assert "CRITICAL" in caption
        assert alert.evidence_hash[:16] in caption

def test_alert_then_resolved_arrive_in_correct_order():

    with tempfile.TemporaryDirectory() as tmp:
        alert = _make_alert(tmp)
        mock_bot = AsyncMock()

        async def run():
            await send_alert(mock_bot, chat_id="123", alert=alert)
            await send_resolved_followup(mock_bot, chat_id="123", alert=alert)

        asyncio.run(run())

        assert mock_bot.send_photo.call_count == 1
        assert mock_bot.send_message.call_count == 1

        photo_call_order = mock_bot.method_calls.index(
            next(c for c in mock_bot.method_calls if c[0] == "send_photo")
        )
        msg_call_order = mock_bot.method_calls.index(
            next(c for c in mock_bot.method_calls if c[0] == "send_message")
        )
        assert photo_call_order < msg_call_order

if __name__ == "__main__":
    test_alert_contains_all_required_fields()
    test_alert_then_resolved_arrive_in_correct_order()
    print("ticket #45/#46 mechanics checks passed (real send NOT validated here — see docstring)")
