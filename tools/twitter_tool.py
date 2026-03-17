"""
tools/twitter_tool.py
─────────────────────
Twitter / X integration scaffold via Tweepy.
Registered tools:
  - twitter_post_tweet(text)
"""

from __future__ import annotations

import logging

import tweepy

from agent.tool_router import register
from core.config import settings

log = logging.getLogger(__name__)


from agent.tool_router import register
from tools.twitter_impl import post_tweet_impl, post_tweet_with_image_impl

log = logging.getLogger(__name__)


@register("twitter_post_tweet")
async def post_tweet(text: str) -> str:
    """Post a tweet."""
    return await post_tweet_impl(text)


@register("twitter_post_tweet_with_image")
async def post_tweet_with_image(text: str, image_path: str) -> str:
    """Post a tweet with an attached image."""
    return await post_tweet_with_image_impl(text, image_path)

