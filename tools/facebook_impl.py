from __future__ import annotations
import logging
import httpx
from typing import Optional
from core.config import settings

log = logging.getLogger(__name__)

_GRAPH_API = "https://graph.facebook.com/v19.0"

async def post_to_page_impl(message: str, image_path: Optional[str] = None) -> str:
    """
    Post a message (and optionally an image) to a Facebook Page.
    """
    if not message:
        raise ValueError("Facebook post message cannot be empty.")

    if not settings.facebook_page_access_token or not settings.facebook_page_id:
        raise RuntimeError(
            "FACEBOOK_PAGE_ACCESS_TOKEN and FACEBOOK_PAGE_ID must be set in .env"
        )

    async with httpx.AsyncClient(timeout=60) as client:
        if image_path:
            # Post photo with caption
            url = f"{_GRAPH_API}/{settings.facebook_page_id}/photos"
            with open(image_path, "rb") as img_file:
                resp = await client.post(
                    url,
                    data={
                        "caption": message,
                        "access_token": settings.facebook_page_access_token,
                    },
                    files={"source": img_file},
                )
        else:
            # Text-only post to feed
            url = f"{_GRAPH_API}/{settings.facebook_page_id}/feed"
            resp = await client.post(
                url,
                data={
                    "message": message,
                    "access_token": settings.facebook_page_access_token,
                },
            )

    if not resp.is_success:
        log.error("Facebook API error: %s – %s", resp.status_code, resp.text)
        raise RuntimeError(f"Facebook API error {resp.status_code}: {resp.text}")

    data = resp.json()
    obj_id = data.get("id", "unknown")
    post_id = data.get("post_id") or obj_id
    log.info("Facebook post created: %s, post_id: %s", obj_id, post_id)
    return f"✅ Facebook post published (id={obj_id})(post_id={post_id})"
