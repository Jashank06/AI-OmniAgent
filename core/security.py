"""
core/security.py
────────────────
Security helpers:
- Tool whitelist validation
- Input sanitisation
- Rate limit helpers (limit strings consumed by slowapi)
"""

from __future__ import annotations

import re
from typing import Any

from core.config import settings
from core.logging_config import get_logger

log = get_logger(__name__)

# ── Allowed tool names ───────────────────────────────────────────────────────
TOOL_WHITELIST: frozenset[str] = frozenset(
    {
        "reddit_submit_post",
        "reddit_comment_reply",
        "telegram_send_message",
        "telegram_reply_to_message",
        "twitter_post_tweet",
        "linkedin_post_update",
        "facebook_post_to_page",
        "instagram_post_image",
        "youtube_upload_video",
        "save_reminder",
        "list_reminders",
        "save_idea",
        "list_ideas",
        "schedule_post",
        "marketing_generate_plan",
        "marketing_run_daily_post",
        "telegram_broadcast_omni",
        "telegram_create_invite",
    }
)

# Characters that should never appear in user-supplied text sent to tools
_DANGEROUS_PATTERN = re.compile(r"[<>{}\[\]\\]")


def is_tool_allowed(tool_name: str) -> bool:
    """Return True if `tool_name` is in the predefined whitelist."""
    allowed = tool_name in TOOL_WHITELIST
    if not allowed:
        log.warning("security.tool_blocked", tool_name=tool_name)
    return allowed


def sanitise_text(text: str, max_length: int = 4096) -> str:
    """
    Strip dangerous characters and enforce a maximum length.
    Does NOT escape for HTML/SQL – tools handle their own encoding.
    """
    cleaned = _DANGEROUS_PATTERN.sub("", text)
    cleaned = cleaned[:max_length]
    return cleaned.strip()


def sanitise_args(args: dict[str, Any]) -> dict[str, Any]:
    """
    Recursively sanitise string values inside a tool argument dict.
    Non-string values are passed through unchanged.
    """
    result: dict[str, Any] = {}
    for key, value in args.items():
        if isinstance(value, str):
            result[key] = sanitise_text(value)
        elif isinstance(value, dict):
            result[key] = sanitise_args(value)
        elif isinstance(value, list):
            result[key] = [
                sanitise_text(v) if isinstance(v, str) else v for v in value
            ]
        else:
            result[key] = value
    return result


# ── Rate limit strings (consumed by slowapi decorators) ──────────────────────
RATE_LIMIT_COMMAND: str = settings.rate_limit_command
RATE_LIMIT_SCHEDULE: str = settings.rate_limit_schedule
