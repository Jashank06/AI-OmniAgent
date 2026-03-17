"""
tools/facebook_tool.py
──────────────────────
Facebook Page integration scaffold via Graph API.
Registered tools:
  - facebook_post_to_page(message)
"""

from __future__ import annotations

import logging

import httpx

from agent.tool_router import register
from tools.facebook_impl import post_to_page_impl

log = logging.getLogger(__name__)


@register("facebook_post_to_page")
async def post_to_page(message: str, image_path: str | None = None) -> str:
    """
    Post a message (and optionally an image) to a Facebook Page.
    """
    return await post_to_page_impl(message, image_path)

