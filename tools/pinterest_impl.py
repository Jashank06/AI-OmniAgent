from __future__ import annotations
import logging
import httpx
from typing import Optional
from core.config import settings

log = logging.getLogger(__name__)

_PINTEREST_API = "https://api.pinterest.com/v5"

async def post_pin_impl(
    image_url: str,
    caption: str,
    board_id: Optional[str] = None,
    link: str = "",
) -> str:
    if not image_url or not caption:
        raise ValueError("image_url and caption are required.")

    token = settings.pinterest_access_token
    board = board_id or settings.pinterest_board_id
    if not token or not board:
        raise RuntimeError("PINTEREST_ACCESS_TOKEN and PINTEREST_BOARD_ID must be set in .env")

    payload = {
        "board_id": board,
        "title": caption[:100],
        "description": caption[:500],
        "media_source": {
            "source_type": "image_url",
            "url": image_url,
        },
    }
    if link:
        payload["link"] = link

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(f"{_PINTEREST_API}/pins", json=payload, headers=headers)

    if resp.status_code not in (200, 201):
        log.error("Pinterest API error: %s – %s", resp.status_code, resp.text)
        raise RuntimeError(f"Pinterest API error {resp.status_code}: {resp.text}")

    pin_id = resp.json().get("id", "unknown")
    return f"✅ Pinterest pin created (id={pin_id})"
