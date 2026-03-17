"""
core/config.py
──────────────
Central settings loaded from environment variables via pydantic-settings.
Import the `settings` singleton throughout the application.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ──────────────────────────────────────────────────
    app_env: str = Field(default="development")
    app_host: str = Field(default="0.0.0.0")
    app_port: int = Field(default=8000)
    secret_key: str = Field(default="changeme")

    # ── MongoDB ──────────────────────────────────────────────────────
    mongo_uri: str = Field(default="mongodb://localhost:27017")
    mongo_db_name: str = Field(default="omniagent")

    # ── Ollama ───────────────────────────────────────────────────────
    ollama_base_url: str = Field(default="http://127.0.0.1:11434")
    ollama_model: str = Field(default="llama3:8b")
    ollama_timeout: int = Field(default=120)

    # ── Reddit ───────────────────────────────────────────────────────
    reddit_client_id: str = Field(default="")
    reddit_client_secret: str = Field(default="")
    reddit_username: str = Field(default="")
    reddit_password: str = Field(default="")
    reddit_user_agent: str = Field(default="OmniAgent/1.0")

    # ── Telegram ─────────────────────────────────────────────────────
    telegram_bot_token: str = Field(default="")
    telegram_default_chat_id: str = Field(default="")

    # ── Twitter / X ──────────────────────────────────────────────────
    twitter_api_key: str = Field(default="")
    twitter_api_secret: str = Field(default="")
    twitter_access_token: str = Field(default="")
    twitter_access_token_secret: str = Field(default="")
    twitter_bearer_token: str = Field(default="")

    # ── LinkedIn ─────────────────────────────────────────────────────
    linkedin_access_token: str = Field(default="")
    linkedin_person_urn: str = Field(default="")

    # ── Facebook ─────────────────────────────────────────────────────
    facebook_page_access_token: str = Field(default="")
    facebook_page_id: str = Field(default="")

    # ── Instagram ────────────────────────────────────────────────────
    instagram_access_token: str = Field(default="")
    instagram_business_account_id: str = Field(default="")

    # ── YouTube ──────────────────────────────────────────────────────
    youtube_client_secrets_file: str = Field(default="client_secrets.json")
    youtube_credentials_file: str = Field(default="youtube_credentials.json")

    # ── HuggingFace (Fine-tuned model) ────────────────────────────────
    hf_api_token: str = Field(default="")
    hf_marketing_model: str = Field(
        default="Jashank06/omniagent-llama3-marketing-v2"
    )
    hf_image_lora_model: str = Field(
        default="Jashank06/omniagent-image-lora"
    )

    # ── Pinterest ────────────────────────────────────────────────────
    pinterest_access_token: str = Field(default="")
    pinterest_board_id: str = Field(default="")

    # ── Slack ────────────────────────────────────────────────────────
    slack_webhook_url: str = Field(default="")

    # ── Discord ─────────────────────────────────────────────────────
    discord_webhook_url: str = Field(default="")

    # ── Product Hunt ────────────────────────────────────────────────
    producthunt_developer_token: str = Field(default="")

    # ── Dev.to ──────────────────────────────────────────────────────
    devto_api_key: str = Field(default="")

    # ── Hashnode ────────────────────────────────────────────────────
    hashnode_token: str = Field(default="")
    hashnode_publication_id: str = Field(default="")

    # ── Quora ────────────────────────────────────────────────────────
    quora_email: str = Field(default="")
    quora_password: str = Field(default="")

    # ── Hacker News ─────────────────────────────────────────────────
    hn_username: str = Field(default="")
    hn_password: str = Field(default="")

    # ── Indie Hackers ───────────────────────────────────────────────
    indiehackers_email: str = Field(default="")
    indiehackers_password: str = Field(default="")

    # ── Marketing Images ────────────────────────────────────────────
    marketing_images_dir: str = Field(default="marketing_images")

    # ── ImgBB (free image hosting for Instagram/Pinterest/blogs) ───
    imgbb_api_key: str = Field(default="")

    # ── Rate Limiting ────────────────────────────────────────────────
    rate_limit_command: str = Field(default="10/minute")
    rate_limit_schedule: str = Field(default="5/minute")

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached settings singleton."""
    return Settings()


# Convenience alias – every module does: from core.config import settings
settings: Settings = get_settings()
