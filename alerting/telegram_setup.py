from __future__ import annotations

import asyncio
import os

from telegram import Bot

async def send_hello_world(token: str, chat_id: str):
    bot = Bot(token=token)
    message = await bot.send_message(chat_id=chat_id, text="hello world — TamperGuard bot is live")
    return message

if __name__ == "__main__":
    token = os.environ.get("TAMPERGUARD_TELEGRAM_TOKEN")
    chat_id = os.environ.get("TAMPERGUARD_TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        raise SystemExit(
            "Set TAMPERGUARD_TELEGRAM_TOKEN and TAMPERGUARD_TELEGRAM_CHAT_ID "
            "env vars first (get these from @BotFather and your target chat)."
        )
    msg = asyncio.run(send_hello_world(token, chat_id))
    print(f"Sent, message_id={msg.message_id}")
    print("DONE WHEN (ticket #44): the bot can post to the target chat on command.")
