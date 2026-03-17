"""
tools/linkedin_tool.py
──────────────────────
LinkedIn integration scaffold via OAuth REST API.
Registered tools:
  - linkedin_post_update(text)
"""

from __future__ import annotations

import logging

import httpx

from agent.tool_router import register
from core.config import settings

log = logging.getLogger(__name__)

_LINKEDIN_API = "https://api.linkedin.com/v2"


from agent.tool_router import register
from tools.linkedin_impl import post_update_impl, post_update_with_image_impl

log = logging.getLogger(__name__)


@register("linkedin_post_update")
async def post_update(text: str) -> str:
    """Share a text update on LinkedIn."""
    return await post_update_impl(text)


@register("linkedin_post_update_with_image")
async def post_update_with_image(text: str, image_path: str) -> str:
    """Share a text update with an image on LinkedIn."""
    return await post_update_with_image_impl(text, image_path)

