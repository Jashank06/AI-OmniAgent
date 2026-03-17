"""
tools/youtube_tool.py
─────────────────────
YouTube Data API v3 scaffold.
Registered tools:
  - youtube_upload_video(title, description, file_path)
"""

from __future__ import annotations

import logging
import os

from agent.tool_router import register
from core.config import settings

log = logging.getLogger(__name__)


@register("youtube_upload_video")
async def upload_video(title: str, description: str, file_path: str) -> str:
    """
    Upload a video to YouTube.

    Parameters
    ----------
    title:
        Video title (max 100 chars).
    description:
        Video description (max 5000 chars).
    file_path:
        Absolute path to the local video file.

    Returns
    -------
    str
        YouTube video URL on success.

    Notes
    -----
    Requires YOUTUBE_CLIENT_SECRETS_FILE and YOUTUBE_CREDENTIALS_FILE in .env.
    On first run, opens browser for OAuth consent.
    Subsequent runs use the cached credentials file.

    Uses googleapiclient (google-api-python-client).
    Import deferred to avoid startup cost when YouTube is unused.
    """
    if not title or not description or not file_path:
        raise ValueError("title, description, and file_path are all required.")

    if not os.path.isfile(file_path):
        raise ValueError(f"Video file not found: {file_path}")

    if len(title) > 100:
        raise ValueError(f"YouTube title too long ({len(title)} chars, max 100).")

    # Deferred imports (heavy google-api libs)
    try:
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
        import google.auth.transport.requests as google_requests
    except ImportError as exc:
        raise RuntimeError(
            "YouTube dependencies not installed. Run: pip install google-api-python-client google-auth-oauthlib"
        ) from exc

    SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
    creds_file = settings.youtube_credentials_file
    secrets_file = settings.youtube_client_secrets_file

    creds = None
    if os.path.exists(creds_file):
        creds = Credentials.from_authorized_user_file(creds_file, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(google_requests.Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(secrets_file, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(creds_file, "w") as f:
            f.write(creds.to_json())

    log.info("Uploading YouTube video: %s", title)

    youtube = build("youtube", "v3", credentials=creds)
    body = {
        "snippet": {
            "title": title,
            "description": description,
            "categoryId": "22",  # People & Blogs
        },
        "status": {"privacyStatus": "private"},  # default private; change when ready
    }

    insert_request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=MediaFileUpload(file_path, chunksize=-1, resumable=True),
    )

    response = None
    while response is None:
        _, response = insert_request.next_chunk()

    video_id = response.get("id", "unknown")
    url = f"https://www.youtube.com/watch?v={video_id}"
    log.info("YouTube video uploaded: %s", url)
    return f"✅ YouTube video uploaded (private): {url}"
