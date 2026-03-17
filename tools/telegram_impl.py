from __future__ import annotations
import logging
from telegram import Bot
from telegram.error import BadRequest, TelegramError
from typing import Optional
from core.config import settings

log = logging.getLogger(__name__)

def _get_bot() -> Bot:
    token = settings.telegram_bot_token
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not set in .env")
    return Bot(token=token)

async def send_message_impl(chat_id: str, text: str) -> str:
    if not chat_id or not text:
        raise ValueError("chat_id and text are required.")
    resolved_chat = chat_id if chat_id.strip() not in ("", "default") else settings.telegram_default_chat_id
    log.info("Sending Telegram message to chat_id=%s", resolved_chat)
    try:
        async with _get_bot() as bot:
            msg = await bot.send_message(chat_id=resolved_chat, text=text, parse_mode="Markdown")
        return f"✅ Telegram message sent (id={msg.message_id}) to chat {resolved_chat}"
    except Exception as exc:
        log.error("Telegram error: %s", exc)
        raise RuntimeError(f"Telegram error: {exc}") from exc

async def send_photo_impl(chat_id: str, image_path: str, caption: Optional[str] = "") -> str:
    if not chat_id or not image_path:
        raise ValueError("chat_id and image_path are required.")
    resolved_chat = chat_id if chat_id.strip() not in ("", "default") else settings.telegram_default_chat_id
    log.info("Sending Telegram photo to chat_id=%s", resolved_chat)
    try:
        async with _get_bot() as bot:
            with open(image_path, "rb") as photo:
                msg = await bot.send_photo(
                    chat_id=resolved_chat,
                    photo=photo,
                    caption=caption[:1024] if caption else None,
                    parse_mode="Markdown",
                )
        return f"✅ Telegram photo sent (id={msg.message_id}) to chat {resolved_chat}"
    except Exception as exc:
        log.error("Telegram error: %s", exc)
        raise RuntimeError(f"Telegram error: {exc}") from exc
