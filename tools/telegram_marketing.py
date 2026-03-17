"""
tools/telegram_marketing.py
───────────────────────────
Specialized Telegram tools for marketing automation.
"""

import logging
from typing import Optional

from agent.tool_router import register
from core.config import settings
from .telegram_tool import send_message

log = logging.getLogger(__name__)


@register("telegram_broadcast_omni")
async def telegram_broadcast_omni(text: str = "", channel_id: Optional[str] = None, message: Optional[str] = None) -> str:
    """
    Broadcast a marketing message to a specific Telegram channel.
    Note: The bot must be an Admin in the channel.
    
    Parameters
    ----------
    text:
        The content of the post (Markdown supported).
    channel_id:
        The @username or ID of the channel. If empty, uses the default marketing channel.
    message:
        Alternative parameter name for text.
    
    Returns
    -------
    str
        Status of the broadcast.
    """
    final_text = message or text
    if not final_text:
        return "❌ Error: 'text' or 'message' required for broadcast."
        
    target = channel_id or settings.telegram_default_chat_id 
    log.info("Broadcasting to Telegram channel: %s", target)
    
    try:
        result = await send_message(chat_id=target, text=final_text)
        return f"📢 Broadcast Success: {result}"
    except Exception as exc:
        log.error("Broadcast failed: %s", exc)
        return f"❌ Broadcast Failed: {exc}"


@register("telegram_create_invite")
async def telegram_create_invite(product_name: str, join_link: str) -> str:
    """
    Create a catchy invitation message to get people to join your marketing channel.
    
    Parameters
    ----------
    product_name:
        Name of the app (e.g. 'Email Sender Pro').
    join_link:
        Link to your Telegram channel.
        
    Returns
    -------
    str
        The invitation message text.
    """
    invite_text = (
        f"🚀 **Join the {product_name} Community!**\n\n"
        f"Get the latest tips, tricks, and updates on how to dominate your email marketing "
        f"while staying private and bypassing Gmail limits.\n\n"
        f"👉 **Join here:** {join_link}\n\n"
        f"Elevate your outreach today! 📬"
    )
    return invite_text
