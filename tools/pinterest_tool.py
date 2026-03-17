"""
tools/pinterest_tool.py
───────────────────────
Pinterest integration via API v5.
Registered tools:
  - pinterest_create_pin(image_url, title, description)
"""

from __future__ import annotations

import logging

import httpx

from agent.tool_router import register
from core.config import settings

log = logging.getLogger(__name__)

_PINTEREST_API = "https://api.pinterest.com/v5"


from agent.tool_router import register
from tools.pinterest_impl import post_pin_impl

log = logging.getLogger(__name__)


@register("pinterest_create_pin")
async def create_pin(
    image_url: str,
    title: str,
    description: str,
    board_id: str | None = None,
    link: str = "",
) -> str:
    """Create a pin on Pinterest with an image."""
    return await post_pin_impl(image_url, description, board_id, link)

