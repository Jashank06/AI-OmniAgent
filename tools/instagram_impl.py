from __future__ import annotations
import logging
import httpx
from typing import Optional
from core.config import settings

log = logging.getLogger(__name__)

_GRAPH_API = "https://graph.facebook.com/v19.0"

async def post_image_impl(image_url: str, caption: str) -> str:
    """
    Publish an image to an Instagram Business account.
    """
    if not image_url or not caption:
        raise ValueError("image_url and caption are both required.")

    if not settings.instagram_access_token or not settings.instagram_business_account_id:
        raise RuntimeError(
            "INSTAGRAM_ACCESS_TOKEN and INSTAGRAM_BUSINESS_ACCOUNT_ID must be set in .env"
        )

    account_id = settings.instagram_business_account_id
    token = settings.instagram_access_token

    log.info("Creating Instagram media container for account %s", account_id)

    async with httpx.AsyncClient(timeout=30) as client:
        # Step 1 – create container
        container_resp = await client.post(
            f"{_GRAPH_API}/{account_id}/media",
            params={
                "image_url": image_url,
                "caption": caption,
                "access_token": token,
            },
        )
        if container_resp.status_code != 200:
            raise RuntimeError(
                f"Instagram container creation failed {container_resp.status_code}: {container_resp.text}"
            )
        container_id = container_resp.json().get("id")
        log.info("Instagram container created: %s", container_id)

        # Step 2 – publish container
        publish_resp = await client.post(
            f"{_GRAPH_API}/{account_id}/media_publish",
            params={"creation_id": container_id, "access_token": token},
        )
        if publish_resp.status_code != 200:
            raise RuntimeError(
                f"Instagram publish failed {publish_resp.status_code}: {publish_resp.text}"
            )

    media_id = publish_resp.json().get("id", "unknown")
    log.info("Instagram image published: %s", media_id)
    return f"✅ Instagram image published (id={media_id})"
