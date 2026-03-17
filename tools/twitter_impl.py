from __future__ import annotations
import logging
import tweepy
from typing import Optional
from core.config import settings

log = logging.getLogger(__name__)

def _get_client() -> tweepy.Client:
    return tweepy.Client(
        bearer_token=settings.twitter_bearer_token,
        consumer_key=settings.twitter_api_key,
        consumer_secret=settings.twitter_api_secret,
        access_token=settings.twitter_access_token,
        access_token_secret=settings.twitter_access_token_secret,
    )

async def post_tweet_impl(text: str) -> str:
    if not text:
        raise ValueError("Tweet text cannot be empty.")
    try:
        client = _get_client()
        response = client.create_tweet(text=text)
        tweet_id = response.data["id"]
        url = f"https://twitter.com/i/web/status/{tweet_id}"
        return f"✅ Tweet posted: {url}"
    except Exception as exc:
        log.error("Twitter error: %s", exc)
        raise RuntimeError(f"Twitter error: {exc}") from exc

async def post_tweet_with_image_impl(text: str, image_path: str) -> str:
    import os
    if not text:
        raise ValueError("Tweet text cannot be empty.")
    if not os.path.isfile(image_path):
        raise ValueError(f"Image file not found: {image_path}")
    try:
        auth = tweepy.OAuth1UserHandler(
            settings.twitter_api_key,
            settings.twitter_api_secret,
            settings.twitter_access_token,
            settings.twitter_access_token_secret,
        )
        api_v1 = tweepy.API(auth)
        media = api_v1.media_upload(filename=image_path)
        client = _get_client()
        response = client.create_tweet(text=text, media_ids=[media.media_id])
        tweet_id = response.data["id"]
        url = f"https://twitter.com/i/web/status/{tweet_id}"
        return f"✅ Tweet with image posted: {url}"
    except Exception as exc:
        log.error("Twitter error: %s", exc)
        raise RuntimeError(f"Twitter error: {exc}") from exc
