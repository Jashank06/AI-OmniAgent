"""
tools/reddit_tool.py
────────────────────
Reddit integration via PRAW.
Registered tools:
  - reddit_submit_post(subreddit, title, body)
  - reddit_comment_reply(comment_id, text)
"""

from __future__ import annotations

import logging

import praw
from praw.exceptions import APIException, PRAWException

from agent.tool_router import register
from core.config import settings

log = logging.getLogger(__name__)


def _get_reddit() -> praw.Reddit:
    """Create and return an authenticated Reddit instance."""
    return praw.Reddit(
        client_id=settings.reddit_client_id,
        client_secret=settings.reddit_client_secret,
        username=settings.reddit_username,
        password=settings.reddit_password,
        user_agent=settings.reddit_user_agent,
    )


@register("reddit_submit_post")
async def submit_post(subreddit: str, title: str, body: str) -> str:
    """
    Submit a self (text) post to a subreddit.

    Parameters
    ----------
    subreddit:
        Target subreddit name (without "r/").
    title:
        Post title (max 300 chars enforced by Reddit).
    body:
        Post body text.

    Returns
    -------
    str
        URL of the submitted post.
    """
    if not subreddit or not title or not body:
        raise ValueError("subreddit, title, and body are all required.")

    if len(title) > 300:
        raise ValueError(f"Reddit title too long ({len(title)} chars, max 300).")

    log.info("Submitting Reddit post to r/%s | title=%r", subreddit, title[:60])

    try:
        reddit = _get_reddit()
        sub = reddit.subreddit(subreddit)
        submission = sub.submit(title=title, selftext=body)
        url = f"https://reddit.com{submission.permalink}"
        log.info("Reddit post submitted: %s", url)
        return f"✅ Reddit post submitted: {url}"
    except APIException as exc:
        log.error("Reddit API error: %s", exc)
        raise RuntimeError(f"Reddit API error: {exc}") from exc
    except PRAWException as exc:
        log.error("PRAW error: %s", exc)
        raise RuntimeError(f"Reddit client error: {exc}") from exc


@register("reddit_comment_reply")
async def comment_reply(comment_id: str, text: str) -> str:
    """
    Reply to a Reddit comment by its ID.

    Parameters
    ----------
    comment_id:
        The base-36 Reddit comment ID (e.g. "abc123").
    text:
        Reply text.

    Returns
    -------
    str
        Confirmation message with reply URL.
    """
    if not comment_id or not text:
        raise ValueError("comment_id and text are required.")

    log.info("Replying to Reddit comment %s", comment_id)

    try:
        reddit = _get_reddit()
        comment = reddit.comment(id=comment_id)
        reply = comment.reply(body=text)
        url = f"https://reddit.com{reply.permalink}"
        log.info("Reddit reply posted: %s", url)
        return f"✅ Reddit reply posted: {url}"
    except APIException as exc:
        log.error("Reddit API error on reply: %s", exc)
        raise RuntimeError(f"Reddit API error: {exc}") from exc
    except PRAWException as exc:
        log.error("PRAW error on reply: %s", exc)
        raise RuntimeError(f"Reddit client error: {exc}") from exc
