"""
tools/content_engine.py
───────────────────────
AI-powered content generation for multi-platform marketing.
Uses local Ollama LLM to produce unique, creative English posts
tailored to each social media platform's style and constraints.
"""

from __future__ import annotations

import logging
import random

import httpx

from core.config import settings

log = logging.getLogger(__name__)

# ── App Details (centralised so all posts stay consistent) ────────────────────
APP_NAME = "Email Sender Pro"
APP_TAGLINE = "AI-Powered Bulk Email Automation for Android"
PLAY_STORE_URL = "https://play.google.com/store/apps/details?id=com.emailsenderpro.app"
WEBSITE_URL = "https://emailsenderprox.online/"

# ── Feature Pool (rotated to avoid repetitive content) ────────────────────────
FEATURES = [
    "AI-generated email copy",
    "Interactive analytics with geo-maps",
    "Google Sheets contact sync",
    "Scheduled & recurring campaigns",
    "Built-in HTML editor with merge tags",
    "SMTP Smart Transporter for inbox delivery",
    "Polls & Forms for audience engagement",
    "Glassmorphism premium UI",
    "Multi-account email management",
    "Real-time open & click tracking",
]

HOOKS = [
    "Stop sending emails the old way.",
    "Your audience is waiting.",
    "Bulk email doesn't have to be ugly.",
    "What if your phone could replace Mailchimp?",
    "90% of marketers waste time on email. Here's how to stop.",
    "From 0 to 10,000 emails — on your Android.",
    "The smartest email tool you've never heard of.",
    "Why are you still copy-pasting emails?",
    "Email marketing, but make it mobile.",
    "One app. Unlimited outreach.",
]

TONES = ["professional", "witty", "urgent", "storytelling", "data-driven", "inspirational"]


async def _call_ollama(prompt: str, max_tokens: int = 500) -> str:
    """Call local Ollama LLM and return generated text."""
    url = f"{settings.ollama_base_url}/api/generate"
    payload = {
        "model": settings.ollama_model,
        "prompt": prompt,
        "stream": False,
        "options": {"num_predict": max_tokens, "temperature": 0.85},
    }

    try:
        async with httpx.AsyncClient(timeout=settings.ollama_timeout) as client:
            resp = await client.post(url, json=payload)
            if resp.is_success:
                return resp.json().get("response", "").strip()
            log.error("Ollama error (%d): %s", resp.status_code, resp.text)
    except Exception as exc:
        log.error("Ollama connection error: %s", exc)

    return ""


def _pick_feature() -> str:
    return random.choice(FEATURES)


def _pick_hook() -> str:
    return random.choice(HOOKS)


def _pick_tone() -> str:
    return random.choice(TONES)


# ── Platform-Specific Generators ─────────────────────────────────────────────

async def generate_social_post(platform: str, focus_area: str = "") -> str:
    """
    Generate a platform-optimised marketing post in English.

    Parameters
    ----------
    platform:
        One of: facebook, instagram, telegram, pinterest, slack,
        devto, hashnode, hackernews, quora, indiehackers
    focus_area:
        Optional focus topic. If empty, a random feature is chosen.

    Returns
    -------
    str
        The generated post text.
    """
    feature = focus_area or _pick_feature()
    hook = _pick_hook()
    tone = _pick_tone()

    generators = {
        "facebook": _gen_facebook,
        "instagram": _gen_instagram,
        "telegram": _gen_telegram,
        "pinterest": _gen_pinterest,
        "slack": _gen_slack,
        "devto": _gen_blog,
        "hashnode": _gen_blog,
        "hackernews": _gen_hackernews,
        "quora": _gen_quora,
        "indiehackers": _gen_indiehackers,
    }

    generator = generators.get(platform.lower())
    if not generator:
        log.warning("Unknown platform: %s, using generic", platform)
        generator = _gen_facebook

    return await generator(feature, hook, tone)


async def _gen_facebook(feature: str, hook: str, tone: str) -> str:
    prompt = f"""Write a Facebook post for '{APP_NAME}' — {APP_TAGLINE}.
Hook: "{hook}"
Feature to highlight: {feature}
Tone: {tone}
Rules: English only. 150-280 characters. Use 2-3 emojis naturally. End with a clear CTA.
Include the Play Store link: {PLAY_STORE_URL}
Return ONLY the post text, nothing else."""
    result = await _call_ollama(prompt, max_tokens=200)
    return result or f"🚀 {hook} Try {APP_NAME} — {feature}. Download now: {PLAY_STORE_URL}"


async def _gen_instagram(feature: str, hook: str, tone: str) -> str:
    prompt = f"""Write an Instagram caption for '{APP_NAME}' — {APP_TAGLINE}.
Hook: "{hook}"
Feature: {feature}
Tone: {tone}
Rules: English only. 150-300 characters. Start with an attention-grabbing line.
Use 3-5 relevant hashtags at the end. Use emojis naturally.
Include: {PLAY_STORE_URL}
Return ONLY the caption text, nothing else."""
    result = await _call_ollama(prompt, max_tokens=250)
    return result or f"📧 {hook}\n\n{feature} — built for mobile marketers.\n\n🔗 {PLAY_STORE_URL}\n\n#EmailMarketing #BulkEmail #AndroidApp #MarTech #Growth"


async def _gen_telegram(feature: str, hook: str, tone: str) -> str:
    prompt = f"""Write a Telegram channel post for '{APP_NAME}' — {APP_TAGLINE}.
Hook: "{hook}"
Feature: {feature}
Tone: {tone}
Rules: English only. Use Telegram Markdown formatting (**bold**, _italic_).
200-400 characters. Use emojis generously. End with Play Store link.
Link: {PLAY_STORE_URL}
Return ONLY the post text, nothing else."""
    result = await _call_ollama(prompt, max_tokens=300)
    return result or f"🔥 **{hook}**\n\n{feature} is now live in {APP_NAME}!\n\n📥 Download: {PLAY_STORE_URL}"


async def _gen_pinterest(feature: str, hook: str, tone: str) -> str:
    prompt = f"""Write a Pinterest pin description for '{APP_NAME}' — {APP_TAGLINE}.
Feature: {feature}
Rules: English only. 100-150 characters. Keyword-rich for SEO. No hashtags.
Include: {WEBSITE_URL}
Return ONLY the description, nothing else."""
    result = await _call_ollama(prompt, max_tokens=120)
    return result or f"{APP_NAME}: {feature}. The best bulk email app for Android. {WEBSITE_URL}"


async def _gen_slack(feature: str, hook: str, tone: str) -> str:
    prompt = f"""Write a Slack announcement for '{APP_NAME}' — {APP_TAGLINE}.
Feature: {feature}
Rules: English only. Professional, concise. 100-200 characters.
Use Slack formatting (*bold*, _italic_). Include the website link.
Link: {WEBSITE_URL}
Return ONLY the message, nothing else."""
    result = await _call_ollama(prompt, max_tokens=150)
    return result or f"📢 *New in {APP_NAME}*: {feature}. Check it out → {WEBSITE_URL}"


async def _gen_blog(feature: str, hook: str, tone: str) -> str:
    prompt = f"""Write a technical blog post for '{APP_NAME}' — {APP_TAGLINE}.
Title hook: "{hook}"
Feature deep-dive: {feature}
Tone: {tone}
Rules: English only. Markdown format. 400-600 words.
Include: introduction, problem statement, how {APP_NAME} solves it, key benefits, CTA.
Play Store: {PLAY_STORE_URL}
Website: {WEBSITE_URL}
Return the full article in markdown starting with the title as # heading."""
    result = await _call_ollama(prompt, max_tokens=800)
    return result or f"# {hook}\n\n{APP_NAME} now features {feature}...\n\n[Download]({PLAY_STORE_URL})"


async def _gen_hackernews(feature: str, hook: str, tone: str) -> str:
    prompt = f"""Write a Hacker News 'Show HN' submission for '{APP_NAME}'.
Feature: {feature}
Rules: English only. Authentic, technical, humble tone. No marketing speak.
Write the title (max 80 chars, starts with "Show HN:") and a short body (150-300 chars).
Format: First line is the title, rest is the body.
Website: {WEBSITE_URL}
Return ONLY the title and body, nothing else."""
    result = await _call_ollama(prompt, max_tokens=250)
    return result or f"Show HN: {APP_NAME} – {feature}\n\nBuilt this to solve my own email outreach pain. {WEBSITE_URL}"


async def _gen_quora(feature: str, hook: str, tone: str) -> str:
    prompt = f"""Write a helpful Quora answer about email marketing that subtly mentions '{APP_NAME}'.
Topic: {feature}
Rules: English only. 200-400 words. Genuinely helpful — not spammy.
Mention {APP_NAME} once naturally as a recommendation, not the main focus.
Include the Play Store link at the end.
Link: {PLAY_STORE_URL}
Return ONLY the answer text, nothing else."""
    result = await _call_ollama(prompt, max_tokens=500)
    return result or f"Great question! {feature} is essential for modern email marketing. One tool I've found useful is {APP_NAME}: {PLAY_STORE_URL}"


async def _gen_indiehackers(feature: str, hook: str, tone: str) -> str:
    prompt = f"""Write an Indie Hackers milestone post for '{APP_NAME}' — {APP_TAGLINE}.
Feature/Milestone: {feature}
Tone: Founder's journey, authentic, sharing learnings.
Rules: English only. 200-400 words. Include what you built, why, lessons learned.
Website: {WEBSITE_URL}
Return ONLY the post text, nothing else."""
    result = await _call_ollama(prompt, max_tokens=500)
    return result or f"🎯 Milestone: Shipped {feature} in {APP_NAME}!\n\nKey learnings from building this...\n\n{WEBSITE_URL}"
