"""
tools/slack_tool.py
───────────────────
Slack integration via Incoming Webhooks.
Registered tools:
  - slack_post_message(text, image_url)
"""

from __future__ import annotations

import logging

import httpx

from agent.tool_router import register
from core.config import settings

log = logging.getLogger(__name__)


from agent.tool_router import register
from tools.slack_impl import post_slack_message_impl

log = logging.getLogger(__name__)


@register("slack_post_message")
async def post_message(text: str, image_url: str | None = None) -> str:
    """Post a message (with optional image) to Slack via webhook."""
    return await post_slack_message_impl(text, image_url)

