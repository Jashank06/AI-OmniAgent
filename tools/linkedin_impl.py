from __future__ import annotations
import logging
import httpx
from typing import Optional
from core.config import settings

log = logging.getLogger(__name__)

_LINKEDIN_API = "https://api.linkedin.com/v2"

async def post_update_impl(text: str) -> str:
    if not text:
        raise ValueError("LinkedIn post text cannot be empty.")
    if not settings.linkedin_access_token or not settings.linkedin_person_urn:
        raise RuntimeError("LINKEDIN_ACCESS_TOKEN and LINKEDIN_PERSON_URN must be set in .env")

    payload = {
        "author": settings.linkedin_person_urn,
        "lifecycleState": "PUBLISHED",
        "specificContent": {
            "com.linkedin.ugc.ShareContent": {
                "shareCommentary": {"text": text},
                "shareMediaCategory": "NONE",
            }
        },
        "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"},
    }
    headers = {
        "Authorization": f"Bearer {settings.linkedin_access_token}",
        "Content-Type": "application/json",
        "X-Restli-Protocol-Version": "2.0.0",
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(f"{_LINKEDIN_API}/ugcPosts", json=payload, headers=headers)

    if resp.status_code not in (200, 201):
        log.error("LinkedIn API error: %s – %s", resp.status_code, resp.text)
        raise RuntimeError(f"LinkedIn API error {resp.status_code}: {resp.text}")

    post_id = resp.headers.get("x-restli-id", "unknown")
    return f"✅ LinkedIn post published (id={post_id})"

async def post_update_with_image_impl(text: str, image_path: str) -> str:
    import os
    if not text or not image_path:
        raise ValueError("text and image_path are both required.")
    if not os.path.isfile(image_path):
        raise ValueError(f"Image file not found: {image_path}")

    if not settings.linkedin_access_token or not settings.linkedin_person_urn:
        raise RuntimeError("LINKEDIN_ACCESS_TOKEN and LINKEDIN_PERSON_URN must be set in .env")

    headers = {
        "Authorization": f"Bearer {settings.linkedin_access_token}",
        "Content-Type": "application/json",
        "X-Restli-Protocol-Version": "2.0.0",
    }
    async with httpx.AsyncClient(timeout=60) as client:
        # Step 1 – Register upload
        register_payload = {
            "registerUploadRequest": {
                "owner": settings.linkedin_person_urn,
                "recipes": ["urn:li:digitalmediaRecipe:feedshare-image"],
                "serviceRelationships": [
                    {"relationshipType": "OWNER", "identifier": "urn:li:userGeneratedContent"}
                ],
            }
        }
        reg_resp = await client.post(f"{_LINKEDIN_API}/assets?action=registerUpload", json=register_payload, headers=headers)
        if reg_resp.status_code not in (200, 201):
            raise RuntimeError(f"LinkedIn register upload failed: {reg_resp.text}")

        reg_data = reg_resp.json()["value"]
        upload_url = reg_data["uploadMechanism"]["com.linkedin.digitalmedia.uploading.MediaUploadHttpRequest"]["uploadUrl"]
        asset = reg_data["asset"]

        # Step 2 – Upload binary
        with open(image_path, "rb") as img_file:
            up_resp = await client.put(upload_url, content=img_file.read(), headers={"Authorization": f"Bearer {settings.linkedin_access_token}"})
        if up_resp.status_code not in (200, 201):
            raise RuntimeError(f"LinkedIn image upload failed: {up_resp.text}")

        # Step 3 – Create share
        share_payload = {
            "author": settings.linkedin_person_urn,
            "lifecycleState": "PUBLISHED",
            "specificContent": {
                "com.linkedin.ugc.ShareContent": {
                    "shareCommentary": {"text": text[:3000]},
                    "shareMediaCategory": "IMAGE",
                    "media": [{"status": "READY", "media": asset}],
                }
            },
            "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"},
        }
        resp = await client.post(f"{_LINKEDIN_API}/ugcPosts", json=share_payload, headers=headers)

    if resp.status_code not in (200, 201):
        raise RuntimeError(f"LinkedIn share failed {resp.status_code}: {resp.text}")

    post_id = resp.headers.get("x-restli-id", "unknown")
    return f"✅ LinkedIn post with image published (id={post_id})"
