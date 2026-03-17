"""
tools/omni_poster.py
────────────────────
OmniAgent Unified Multi-Platform Poster.

Pipeline:
  1. Pick an image from marketing_images/
  2. Post to Facebook FIRST to get a public image URL (free hosting!)
  3. Use that public URL for Instagram, Pinterest, blogs, Slack
  4. Generate platform-specific content via content_engine
  5. Post to all active platforms
  6. Archive the image + log results

Usage:
  python tools/omni_poster.py                     # Post to all active platforms
  python tools/omni_poster.py --platform telegram  # Test single platform
  python tools/omni_poster.py --dry-run            # Preview without posting
"""

from __future__ import annotations

import asyncio
import argparse
import logging
import os
import sys
from datetime import datetime
from typing import Optional, List, Dict, Union, Tuple

# Add parent dir to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

import httpx

from core.config import settings
from tools.image_manager import (
    pick_image,
    archive_image,
    upload_to_imgbb,
    log_post,
    was_posted,
    get_shared_public_url,
)
from tools.content_engine import generate_social_post

log = logging.getLogger(__name__)

# ── Platform Availability Checks ──────────────────────────────────────────────

def _is_placeholder(value: str) -> bool:
    """Check if a credential value is a placeholder."""
    if not value:
        return True
    placeholders = {"your_", "changeme", "placeholder", "urn:li:person:your_"}
    return any(value.lower().startswith(p) for p in placeholders)


def get_active_platforms() -> list[str]:
    """Return list of platforms with valid credentials."""
    active = []

    # Facebook (Graph API)
    if not _is_placeholder(settings.facebook_page_access_token) and not _is_placeholder(settings.facebook_page_id):
        active.append("facebook")

    # Instagram (Graph API — same token as Facebook)
    if not _is_placeholder(settings.instagram_access_token) and not _is_placeholder(settings.instagram_business_account_id):
        active.append("instagram")

    # Telegram
    if not _is_placeholder(settings.telegram_bot_token):
        active.append("telegram")

    # Pinterest (Disabled for now due to token issues)
    # if not _is_placeholder(settings.pinterest_access_token):
    #     active.append("pinterest")

    # Slack
    if not _is_placeholder(settings.slack_webhook_url):
        active.append("slack")

    # Twitter / X
    if not _is_placeholder(settings.twitter_api_key) and not _is_placeholder(settings.twitter_bearer_token):
        active.append("twitter")

    # LinkedIn
    if not _is_placeholder(settings.linkedin_access_token) and not _is_placeholder(settings.linkedin_person_urn):
        active.append("linkedin")

    # Dev.to
    if not _is_placeholder(settings.devto_api_key):
        active.append("devto")

    # Hashnode
    if not _is_placeholder(settings.hashnode_token):
        active.append("hashnode")

    # Quora (browser automation)
    if not _is_placeholder(settings.quora_email) and not _is_placeholder(settings.quora_password):
        active.append("quora")

    # Hacker News (browser automation)
    if not _is_placeholder(settings.hn_username) and not _is_placeholder(settings.hn_password):
        active.append("hackernews")

    # Indie Hackers (browser automation)
    if not _is_placeholder(settings.indiehackers_email) and not _is_placeholder(settings.indiehackers_password):
        active.append("indiehackers")

    return active


# ── Individual Platform Posters ───────────────────────────────────────────────

async def post_to_facebook_and_get_url(text: str, image_path: Optional[str]) -> tuple[str, Optional[str]]:
    """
    Post to Facebook with image and extract the public image URL.
    
    Returns
    -------
    tuple[str, Optional[str]]
        (result_message, public_image_url)
    """
    from tools.facebook_impl import post_to_page_impl
    result = await post_to_page_impl(message=text, image_path=image_path)

    # Extract photo ID from result: "✅ Facebook post published (id=PHOTO_ID)(post_id=POST_ID)"
    public_url = None
    if image_path and "(id=" in result:
        try:
            obj_id = result.split("(id=")[-1].split(")")[0]
            api_url = f"https://graph.facebook.com/v19.0/{obj_id}"
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.get(api_url, params={
                    "fields": "images,source",
                    "access_token": settings.facebook_page_access_token,
                })
                if resp.is_success:
                    data = resp.json()
                    public_url = (
                        data.get("images", [{}])[0].get("source")
                        or data.get("source")
                    )
                    log.info("Extracted Facebook photo URL: %s", public_url[:60] if public_url else None)
        except Exception as exc:
            log.warning("Could not extract Facebook photo URL: %s", exc)

    return result, public_url


async def post_to_facebook(text: str, image_path: Optional[str], public_url: Optional[str]) -> str:
    """Post to Facebook with image (used when Facebook is not the first poster)."""
    from tools.facebook_impl import post_to_page_impl
    return await post_to_page_impl(message=text, image_path=image_path)


async def post_to_instagram(text: str, image_path: Optional[str], public_url: Optional[str]) -> str:
    """Post to Instagram (requires public URL)."""
    if not public_url:
        return "⏩ Instagram skipped: No public image URL available"
    from tools.instagram_impl import post_image_impl
    return await post_image_impl(image_url=public_url, caption=text)


async def post_to_telegram(text: str, image_path: Optional[str], public_url: Optional[str]) -> str:
    """Post to Telegram channel with photo."""
    channel = settings.telegram_default_chat_id
    if image_path:
        from tools.telegram_impl import send_photo_impl, send_message_impl
    if image_path:
        return await send_photo_impl(chat_id=channel, image_path=image_path, caption=text)
    else:
        return await send_message_impl(chat_id=channel, text=text)


async def post_to_pinterest(text: str, image_path: Optional[str], public_url: Optional[str]) -> str:
    """Create a Pinterest pin."""
    if not public_url:
        return "⏩ Pinterest skipped: No public image URL available"
    from tools.pinterest_impl import post_pin_impl
    from tools.content_engine import WEBSITE_URL
    return await post_pin_impl(
        image_url=public_url,
        caption=text,
        board_id=settings.pinterest_board_id,
        link=WEBSITE_URL
    )


async def post_to_slack(text: str, image_path: Optional[str], public_url: Optional[str]) -> str:
    """Post to Slack workspace."""
    from tools.slack_impl import post_slack_message_impl
    return await post_slack_message_impl(text=text, image_url=public_url)


async def post_to_twitter(text: str, image_path: Optional[str], public_url: Optional[str]) -> str:
    """Post tweet with image."""
    if image_path:
        from tools.twitter_impl import post_tweet_with_image_impl
        return await post_tweet_with_image_impl(text=text[:280], image_path=image_path)
    else:
        from tools.twitter_impl import post_tweet_impl
        return await post_tweet_impl(text=text[:280])


async def post_to_linkedin(text: str, image_path: Optional[str], public_url: Optional[str]) -> str:
    """Post to LinkedIn with image."""
    if image_path:
        from tools.linkedin_impl import post_update_with_image_impl
        return await post_update_with_image_impl(text=text, image_path=image_path)
    else:
        from tools.linkedin_impl import post_update_impl
        return await post_update_impl(text=text)


async def post_to_devto(text: str, image_path: Optional[str], public_url: Optional[str]) -> str:
    """Post article to Dev.to."""
    from tools.blog_poster import post_to_devto as _post_devto
    # Extract title from first markdown heading, or generate one
    lines = text.strip().split("\n")
    title = lines[0].lstrip("# ").strip() if lines[0].startswith("#") else f"🚀 {lines[0][:80]}"
    body = "\n".join(lines[1:]).strip() if len(lines) > 1 else text
    # Embed image in article if we have a public URL
    if public_url:
        body = f"![Cover Image]({public_url})\n\n{body}"
    return "✅ Dev.to posted" if await _post_devto(title, body) else "❌ Dev.to failed"


async def post_to_hashnode(text: str, image_path: Optional[str], public_url: Optional[str]) -> str:
    """Post article to Hashnode."""
    from tools.blog_poster import post_to_hashnode as _post_hashnode
    lines = text.strip().split("\n")
    title = lines[0].lstrip("# ").strip() if lines[0].startswith("#") else f"🚀 {lines[0][:80]}"
    body = "\n".join(lines[1:]).strip() if len(lines) > 1 else text
    if public_url:
        body = f"![Cover Image]({public_url})\n\n{body}"
    pub_id = settings.hashnode_publication_id if not _is_placeholder(settings.hashnode_publication_id) else None
    return "✅ Hashnode posted" if await _post_hashnode(title, body, pub_id) else "❌ Hashnode failed"


async def post_to_hackernews(text: str, image_path: Optional[str], public_url: Optional[str]) -> str:
    """Post to Hacker News (browser automation)."""
    from tools.hn_poster import run_hn_poster
    await run_hn_poster(platform="hn", headless=True)
    return "✅ Hacker News post attempted"


async def post_to_quora(text: str, image_path: Optional[str], public_url: Optional[str]) -> str:
    """Run Quora bot (browser automation)."""
    from tools.quora_bot import run_quora_bot
    results = await run_quora_bot(max_per_keyword=1, headless=True)
    answers = results.get("answers", 0)
    if answers > 0:
        return f"✅ Quora: {answers} answers posted"
    else:
        return "❌ Quora failed: 0 answers posted (login or search error)"


async def post_to_indiehackers(text: str, image_path: Optional[str], public_url: Optional[str]) -> str:
    """Post to Indie Hackers (browser automation)."""
    from tools.hn_poster import run_hn_poster
    await run_hn_poster(platform="indie", headless=True)
    return "✅ Indie Hackers post attempted"


# ── Platform Router ───────────────────────────────────────────────────────────

PLATFORM_HANDLERS = {
    "facebook": post_to_facebook,
    "instagram": post_to_instagram,
    "telegram": post_to_telegram,
    "pinterest": post_to_pinterest,
    "slack": post_to_slack,
    "twitter": post_to_twitter,
    "linkedin": post_to_linkedin,
    "devto": post_to_devto,
    "hashnode": post_to_hashnode,
    "hackernews": post_to_hackernews,
    "quora": post_to_quora,
    "indiehackers": post_to_indiehackers,
}

# Platforms that support image posting
IMAGE_PLATFORMS = {"facebook", "instagram", "telegram", "pinterest", "slack", "twitter", "linkedin"}

# Platforms that need blog-style long content
BLOG_PLATFORMS = {"devto", "hashnode"}

# Browser automation platforms (run separately, not with image)
BROWSER_PLATFORMS = {"hackernews", "quora", "indiehackers"}


# ── Main Orchestrator ─────────────────────────────────────────────────────────

async def run_omni_poster(
    platforms: list[str] | None = None,
    dry_run: bool = False,
    focus_area: str = "",
) -> dict[str, str]:
    """
    Execute the full multi-platform posting pipeline.

    Parameters
    ----------
    platforms:
        List of platforms to post to. If None, posts to all active.
    dry_run:
        If True, generates content but doesn't actually post.
    focus_area:
        Optional topic focus for content generation.

    Returns
    -------
    dict
        Platform → result message mapping.
    """
    results = {}
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Determine target platforms
    active = get_active_platforms()
    targets = platforms if platforms else active
    targets = [p for p in targets if p in active]

    if not targets:
        print("❌ No active platforms found. Check your .env credentials.")
        return {"error": "No active platforms"}

    print(f"\n{'='*60}")
    print(f"  🚀 OmniAgent Unified Poster — {timestamp}")
    print(f"  📋 Active platforms: {', '.join(targets)}")
    print(f"  {'🧪 DRY RUN MODE' if dry_run else '🔴 LIVE MODE'}")
    print(f"{'='*60}\n")

    # Step 1 — Pick an image
    # We pass targets to pick_image so it finds one that hasn't been posted to all of them
    image_path = pick_image(target_platforms=targets)
    public_url = None

    if image_path:
        print(f"📸 Selected image: {os.path.basename(image_path)}")
        # Check if we already have a public URL from a previous platform in this cycle
        public_url = get_shared_public_url(image_path)
        if public_url:
            print(f"🔗 Reusing existing public URL: {public_url[:60]}...")
    else:
        print("📝 No pending/new images in marketing_images/ — posting text-only where possible.")

    # Step 2 — Post to Facebook FIRST to get a public URL for the image
    # (Facebook hosts the image for free, and we reuse its URL for Instagram/Pinterest/blogs)
    fb_public_url = None
    if "facebook" in targets and image_path and not dry_run:
        print(f"\n{'─'*40}")
        print("📤 [FACEBOOK] (posting first to get public image URL)")

        if was_posted(image_path, "facebook"):
            print("  ⏩ Already posted this image to Facebook. Skipping.")
            results["facebook"] = "skipped (duplicate)"
        else:
            try:
                fb_content = await generate_social_post("facebook", focus_area)
                print(f"  ✍️  Generated content ({len(fb_content)} chars)")
                fb_result, fb_public_url = await post_to_facebook_and_get_url(fb_content, image_path)
                print(f"  {fb_result}")
                results["facebook"] = fb_result
                log_post(image_path, "facebook", fb_result)

                if fb_public_url:
                    public_url = fb_public_url
                    print(f"  🔗 Got public URL from Facebook: {public_url[:60]}...")
                    # Update log immediately so other platforms can see it
                    log_post(image_path, "facebook", fb_result, public_url=fb_public_url)
                else:
                    print("  ⚠️  Could not extract public URL from Facebook photo.")
                    results["facebook"] = fb_result
                    log_post(image_path, "facebook", fb_result)
            except Exception as exc:
                error = f"❌ Facebook posting failed: {exc}"
                print(f"  {error}")
                results["facebook"] = error
                log.error("Facebook failed: %s", exc)

    # Fallback to ImgBB if Facebook didn't give us a URL
    if not public_url and image_path and not dry_run:
        needs_public = any(p in targets for p in ("instagram", "devto", "hashnode", "slack"))
        if needs_public:
            print("☁️  Trying ImgBB as fallback for public URL...")
            public_url = await upload_to_imgbb(image_path)
            if public_url:
                print(f"✅ ImgBB URL: {public_url}")
            else:
                print("⚠️  No public URL available. Some platforms may skip image.")

    # Step 3 — Generate content and post to each platform
    for platform in targets:
        # Facebook was already handled in Step 2 (pre-loop) — skip it here to avoid duplicate
        if platform == "facebook" and "facebook" in results:
            continue

        print(f"\n{'─'*40}")
        print(f"📤 [{platform.upper()}]")

        # Check duplication (only for image platforms; browser platforms have their own dedup)
        if image_path and was_posted(image_path, platform):
            print(f"  ⏩ Already posted this image to {platform}. Skipping.")
            results[platform] = "skipped (duplicate)"
            continue

        # Generate platform-specific content
        try:
            content = await generate_social_post(platform, focus_area)
            print(f"  ✍️  Generated content ({len(content)} chars)")
            if dry_run:
                print(f"  📝 Preview:\n{content[:300]}{'...' if len(content) > 300 else ''}")
                results[platform] = "dry-run OK"
                continue
        except Exception as exc:
            print(f"  ❌ Content generation failed: {exc}")
            results[platform] = f"content error: {exc}"
            continue

        # Post
        handler = PLATFORM_HANDLERS.get(platform)
        if not handler:
            results[platform] = "unknown platform"
            continue

        try:
            result = await handler(content, image_path, public_url)
            print(f"  {result}")
            results[platform] = result

            # Log successful post (pass public_url so future cycles can reuse it)
            if image_path:
                log_post(image_path, platform, result, public_url=public_url if platform in ("instagram", "slack") else None)
        except Exception as exc:
            error_msg = f"❌ {platform} posting failed: {exc}"
            print(f"  {error_msg}")
            results[platform] = error_msg
            log.error("Platform %s failed: %s", platform, exc)

    # Step 4 — Archive image (only if it has been posted to ALL active image platforms)
    if image_path and not dry_run:
        from tools.image_manager import is_fully_posted
        if is_fully_posted(image_path):
            archived_path = archive_image(image_path)
            print(f"\n📦 Image fully posted and archived: {os.path.basename(archived_path)}")
        else:
            print(f"\n⏳ Image kept in folder (still pending on some platforms).")

    # Summary
    print(f"\n{'='*60}")
    print("  📊 POSTING SUMMARY")
    print(f"{'='*60}")
    for platform, result in results.items():
        status = "✅" if result.startswith("✅") or result == "dry-run OK" else "❌"
        print(f"  {status} {platform}: {result[:80]}")
    print(f"{'='*60}\n")

    return results


# ── CLI ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")

    parser = argparse.ArgumentParser(description="OmniAgent Unified Multi-Platform Poster")
    parser.add_argument("--platform", type=str, default=None,
                        help="Single platform to post to (e.g. telegram, facebook)")
    parser.add_argument("--platforms", type=str, default=None,
                        help="Comma-separated platforms (e.g. telegram,facebook,slack)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Preview without actually posting")
    parser.add_argument("--focus", type=str, default="",
                        help="Topic focus for content generation")
    parser.add_argument("--list", action="store_true",
                        help="List active platforms and exit")

    args = parser.parse_args()

    if args.list:
        active = get_active_platforms()
        print(f"Active platforms ({len(active)}): {', '.join(active)}")
        sys.exit(0)

    platforms = None
    if args.platform:
        platforms = [args.platform]
    elif args.platforms:
        platforms = [p.strip() for p in args.platforms.split(",")]

    asyncio.run(run_omni_poster(
        platforms=platforms,
        dry_run=args.dry_run,
        focus_area=args.focus,
    ))
