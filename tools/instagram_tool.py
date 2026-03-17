"""
tools/instagram_tool.py
───────────────────────
Instagram Business integration scaffold via Graph API.
Registered tools:
  - instagram_post_image(image_url, caption)
"""

from __future__ import annotations

import logging

import httpx

from agent.tool_router import register
from tools.instagram_impl import post_image_impl

log = logging.getLogger(__name__)


@register("instagram_post_image")
async def post_image(image_url: str, caption: str) -> str:
    """
    Publish an image to an Instagram Business account.
    """
    return await post_image_impl(image_url, caption)

