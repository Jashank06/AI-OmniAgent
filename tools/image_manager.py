"""
tools/image_manager.py
──────────────────────
Manages the marketing images folder:
  - pick_image()      → Returns path of the next unused image
  - archive_image()   → Moves used image to archived/ with timestamp
  - upload_to_imgbb() → Uploads local image and returns public URL
  - get_post_log()    → Returns the deduplication log
"""

from __future__ import annotations

import base64
import json
import logging
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional

import httpx

from core.config import settings

log = logging.getLogger(__name__)

# ── Paths ─────────────────────────────────────────────────────────────────────
_BASE_DIR = Path(settings.marketing_images_dir)
_ARCHIVE_DIR = _BASE_DIR / "archived"
_POST_LOG = _BASE_DIR / "post_log.json"

SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}


def _ensure_dirs():
    """Create directories if they don't exist."""
    _BASE_DIR.mkdir(parents=True, exist_ok=True)
    _ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)


def get_post_log() -> dict:
    """Load the deduplication log (image → list of platforms posted to)."""
    if _POST_LOG.exists():
        try:
            return json.loads(_POST_LOG.read_text())
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def save_post_log(log_data: dict):
    """Persist the deduplication log."""
    _ensure_dirs()
    _POST_LOG.write_text(json.dumps(log_data, indent=2))


def pick_image(target_platforms: Optional[list[str]] = None) -> Optional[str]:
    """
    Pick the oldest image from marketing_images/ that has not been posted
    to all the current target platforms.

    Parameters
    ----------
    target_platforms:
        List of platforms we want to post to in the current run.
        If provided, we pick an image that hasn't been posted to at least one of these.

    Returns
    -------
    str or None
        Absolute path to the image, or None if folder is empty or all images fully used.
    """
    _ensure_dirs()

    images = sorted(
        [
            f for f in _BASE_DIR.iterdir()
            if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS
        ],
        key=lambda f: f.stat().st_mtime,  # oldest first
    )

    if not images:
        log.warning("No images found in %s", _BASE_DIR)
        return None

    if target_platforms:
        for img in images:
            # Pick the first (oldest) image that hasn't been posted to EVERY target platform
            if not all(was_posted(str(img), p) for p in target_platforms):
                log.info("Picked image: %s (need to post to: %s)", img.name, target_platforms)
                return str(img.resolve())
        log.warning("All images in %s have already been posted to %s", _BASE_DIR, target_platforms)
        return None

    chosen = images[0]
    log.info("Picked image: %s", chosen.name)
    return str(chosen.resolve())


def archive_image(image_path: str) -> str:
    """
    Move a used image to the archived/ folder with a timestamp prefix.

    Returns
    -------
    str
        New path of the archived image.
    """
    _ensure_dirs()
    src = Path(image_path)
    if not src.exists():
        log.warning("Image to archive not found: %s", image_path)
        return image_path

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = _ARCHIVE_DIR / f"{timestamp}_{src.name}"
    shutil.move(str(src), str(dest))
    log.info("Archived image: %s → %s", src.name, dest.name)
    return str(dest)


def log_post(image_path: str, platform: str, post_id: str = "", public_url: Optional[str] = None):
    """Record that an image was posted to a platform, optionally saving the public URL."""
    data = get_post_log()
    image_key = Path(image_path).name
    if image_key not in data:
        data[image_key] = {"posts": [], "public_url": None}
    
    # Handle old format
    if isinstance(data[image_key], list):
        data[image_key] = {"posts": data[image_key], "public_url": None}

    data[image_key]["posts"].append({
        "platform": platform,
        "post_id": post_id,
        "posted_at": datetime.now().isoformat(),
    })
    
    if public_url:
        data[image_key]["public_url"] = public_url
        
    save_post_log(data)


def was_posted(image_path: str, platform: str) -> bool:
    """Check if an image was already posted to a specific platform."""
    data = get_post_log()
    image_key = Path(image_path).name
    entry = data.get(image_key, {})
    
    # Handle old format (list of dicts)
    if isinstance(entry, list):
        return any(e["platform"] == platform for e in entry)
        
    # Handle new format (dict with "posts" key)
    posts = entry.get("posts", [])
    return any(e["platform"] == platform for e in posts)


def is_fully_posted(image_path: str) -> bool:
    """
    Check if an image has been posted to all active social platforms
    that require images.
    """
    # Import here to avoid circular dependency
    from tools.omni_poster import IMAGE_PLATFORMS, get_active_platforms
    
    active = get_active_platforms()
    required = [p for p in IMAGE_PLATFORMS if p in active]
    
    if not required:
        return True
        
    return all(was_posted(image_path, p) for p in required)


def get_shared_public_url(image_path: str) -> Optional[str]:
    """Retrieve a previously generated public URL for an image (e.g. from Facebook or ImgBB)."""
    data = get_post_log()
    image_key = Path(image_path).name
    entry = data.get(image_key, {})
    
    if isinstance(entry, dict):
        return entry.get("public_url")
    return None


async def upload_to_imgbb(image_path: str) -> Optional[str]:
    """
    Upload a local image to ImgBB and return the public URL.

    Falls back to encoding as data URI if no API key is configured.
    
    Returns
    -------
    str or None
        Public URL of the uploaded image.
    """
    api_key = settings.imgbb_api_key
    if not api_key:
        log.warning("IMGBB_API_KEY not set. Attempting free upload without key.")
        # ImgBB allows keyless uploads on their free tier with limits
        api_key = ""

    try:
        with open(image_path, "rb") as f:
            image_data = base64.b64encode(f.read()).decode("utf-8")

        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                "https://api.imgbb.com/1/upload",
                data={
                    "key": api_key,
                    "image": image_data,
                    "name": Path(image_path).stem,
                },
            )

        if resp.is_success:
            url = resp.json()["data"]["url"]
            log.info("Image uploaded to ImgBB: %s", url)
            return url
        else:
            log.error("ImgBB upload failed (%d): %s", resp.status_code, resp.text)
            return None

    except Exception as exc:
        log.error("ImgBB upload error: %s", exc)
        return None
