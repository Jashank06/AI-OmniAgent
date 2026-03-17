from __future__ import annotations
import logging
import httpx
from typing import Optional
from core.config import settings

log = logging.getLogger(__name__)

async def post_slack_message_impl(text: str, image_url: Optional[str] = None) -> str:
    if not text:
        raise ValueError("Slack message text cannot be empty.")

    webhook_url = settings.slack_webhook_url
    if not webhook_url or webhook_url.startswith("your_"):
        raise RuntimeError("SLACK_WEBHOOK_URL must be set in .env")

    blocks = [
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": text},
        }
    ]

    if image_url:
        blocks.append({
            "type": "image",
            "image_url": image_url,
            "alt_text": "Marketing image",
        })

    payload = {"text": text, "blocks": blocks}

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(webhook_url, json=payload)

    if resp.status_code != 200:
        log.error("Slack webhook error: %s – %s", resp.status_code, resp.text)
        raise RuntimeError(f"Slack webhook error {resp.status_code}: {resp.text}")

    return "✅ Slack message posted"
