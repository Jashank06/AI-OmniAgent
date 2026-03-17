"""
tools/telegram_tool.py
──────────────────────
Telegram integration via python-telegram-bot (async).
Registered tools:
  - telegram_send_message(chat_id, text)
  - telegram_reply_to_message(chat_id, message_id, text)
"""

from __future__ import annotations

import logging

from telegram import Bot
from telegram.error import BadRequest, TelegramError

from agent.tool_router import register
from core.config import settings

log = logging.getLogger(__name__)


def _get_bot() -> Bot:
    """Return a configured Telegram Bot instance."""
    token = settings.telegram_bot_token
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not set in .env")
    return Bot(token=token)


from agent.tool_router import register
from tools.telegram_impl import send_message_impl, send_photo_impl

log = logging.getLogger(__name__)


@register("telegram_send_message")
async def send_message(chat_id: str, text: str) -> str:
    """Send a message to a Telegram chat."""
    return await send_message_impl(chat_id, text)


@register("telegram_send_photo")
async def send_photo(chat_id: str, image_path: str, caption: str = "") -> str:
    """Send a photo with optional caption to a Telegram chat."""
    return await send_photo_impl(chat_id, image_path, caption)

