"""
hn_poster.py
────────────
OmniAgent Hacker News & Indie Hackers Auto-Poster.

Strategy:
  - Hacker News HAS an official API for reading but NOT for posting.
  - Posting requires a real browser session (like Quora bot).
  - We use Playwright to log in and submit a "Show HN" post.
  - The AI writes a compelling technical story about the app.

⚠️ WARNING: HN has strict rules against spam.
  - Post only 1 "Show HN" per week maximum.
  - The post MUST provide genuine value (which our AI ensures).
  - We also support posting on Indie Hackers which has a proper API.

Usage:
    python3 tools/hn_poster.py --platform hn       # Post to Hacker News
    python3 tools/hn_poster.py --platform indie     # Post to Indie Hackers

Credentials go in .env:
    HN_USERNAME=your_hn_username
    HN_PASSWORD=your_hn_password
    INDIEHACKERS_USERNAME=your_ih_username
    INDIEHACKERS_PASSWORD=your_ih_password
"""

import os
import sys
import asyncio
import random
import argparse
import time
from datetime import datetime

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from playwright.async_api import async_playwright, Page
from llm.hf_client import hf_client

# ── Credentials ───────────────────────────────────────────────────────────────
HN_USERNAME          = os.environ.get("HN_USERNAME", "")
HN_PASSWORD          = os.environ.get("HN_PASSWORD", "")
IH_EMAIL             = os.environ.get("INDIEHACKERS_EMAIL", "")
IH_PASSWORD          = os.environ.get("INDIEHACKERS_PASSWORD", "")

# ── Show HN Post Templates ────────────────────────────────────────────────────
SHOW_HN_TITLE_OPTIONS = [
    "Show HN: I built an AI-powered bulk email app for Android (free, open approach)",
    "Show HN: Email Sender Pro – bypass SMTP limits with a smart Android app",
    "Show HN: I used Llama-3 to build an email marketing assistant for Android",
    "Show HN: An Android app that lets small businesses run email campaigns for free",
    "Show HN: Mass email from Android? I built a tool for small business outreach",
    "Show HN: Solo dev building an AI email marketing platform for mobile",
    "Show HN: How I achieved 99.8% email delivery from an Android app",
    "Show HN: Automating bulk emails on Android with local AI-generated copy",
    "Show HN: I built the simplest way to send mass emails from your phone",
]

# ── Deduplication ─────────────────────────────────────────────────────────────
HISTORY_FILE_HN = os.path.join("output", "hn_history.txt")

def is_already_posted(title: str) -> bool:
    """Check if this title has been posted recently."""
    if not os.path.exists(HISTORY_FILE_HN):
        return False
    with open(HISTORY_FILE_HN, "r") as f:
        return title.strip() in f.read()

def mark_as_posted(title: str):
    """Save the title to history."""
    os.makedirs("output", exist_ok=True)
    with open(HISTORY_FILE_HN, "a") as f:
        f.write(f"{title.strip()}\n")

# ── Helpers ───────────────────────────────────────────────────────────────────

async def human_type(page: Page, text: str):
    """Type text with realistic random character delays."""
    for char in text:
        await page.keyboard.type(char)
        await asyncio.sleep(random.uniform(0.03, 0.09))

async def human_delay(min_s=1.0, max_s=3.0):
    await asyncio.sleep(random.uniform(min_s, max_s))

async def generate_hn_post() -> dict:
    """Use LLM to generate a compelling, authentic 'Show HN' story."""
    instruction = (
        "Write a compelling 'Show HN' post for Hacker News about an Android app called "
        "'Email Sender Pro'. The post should:\n"
        "1. Open with the personal story of why you built it\n"
        "2. Explain 2-3 key technical challenges you solved (SMTP limits, AI copy writing)\n"
        "3. Share actual metrics (38% open rate, 99.8% delivery rate)\n"
        "4. Welcome honest feedback from the tech community\n"
        "5. End with the Play Store link\n"
        "Tone: Authentic, humble, technical. NOT salesy. Max 400 words."
    )
    
    print("🧠 Generating AI story for Hacker News...")
    try:
        body = await hf_client.generate(
            instruction=instruction,
            input_text="App: Email Sender Pro | Platform: Android | Link: https://play.google.com/store/apps/details?id=com.emailsenderpro.app&pcampaignid=web_share | Web: https://emailsenderprox.online/",
            max_new_tokens=600,
            temperature=0.75,
            repetition_penalty=1.1
        )
        title = random.choice(SHOW_HN_TITLE_OPTIONS)
        url = "https://emailsenderprox.online/" # Promoting website on HN often works better
        return {"title": title, "body": body.strip(), "url": url}
    except Exception as e:
        print(f"❌ LLM error: {e}")
        return {}

# ── Hacker News Poster ────────────────────────────────────────────────────────

async def post_to_hackernews(context, post: dict) -> bool:
    """Login to HN and submit the 'Show HN' post."""
    if not HN_USERNAME or not HN_PASSWORD:
        print("❌ HN_USERNAME and HN_PASSWORD not set in .env")
        return False

    page = await context.new_page()
    await page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

    try:
        print("🔐 Logging into Hacker News...")
        await page.goto("https://news.ycombinator.com/login", wait_until="domcontentloaded")
        await human_delay(2, 3)

        await human_type(page, HN_USERNAME)
        await page.press('input[name="acct"]', "Tab")
        await human_delay(0.5, 1)
        await human_type(page, HN_PASSWORD)
        await human_delay(0.5, 1)
        await page.press('input[name="pw"]', "Enter")
        await page.wait_for_load_state("networkidle", timeout=15000)

        if "login" in page.url:
            print("❌ HN login failed. Check your username/password.")
            return False
        print("   ✅ Logged into Hacker News!")

        # Navigate to the submit page
        print("✍️ Submitting 'Show HN' post...")
        await page.goto("https://news.ycombinator.com/submit", wait_until="domcontentloaded")
        await human_delay(2, 3)

        # Fill in the post
        await page.click('input[name="title"]')
        await human_type(page, post["title"])
        await human_delay(1, 2)

        await page.fill('input[name="url"]', post["url"])
        await human_delay(0.5, 1)

        # HN submit page also has a text area for "text" (no URL option)
        try:
            await page.fill('textarea[name="text"]', post["body"])
        except Exception:
            pass  # URL-based posts might not have text field visible

        await human_delay(2, 3)

        # Click submit
        await page.click('input[type="submit"]')
        await page.wait_for_load_state("networkidle", timeout=15000)
        await human_delay(3, 5)

        # Check if we're on the HN front page or our post URL (redirect after success)
        if "news.ycombinator.com/item" in page.url or "newest" in page.url:
            print(f"   ✅ Post submitted! URL: {page.url}")
            return True
        else:
            print(f"   ⚠️ Post may not have submitted. Current URL: {page.url}")
            return False

    except Exception as e:
        print(f"❌ HN posting error: {e}")
        return False
    finally:
        await page.close()

# ── Indie Hackers Poster ──────────────────────────────────────────────────────

async def post_to_indiehackers(context, post: dict) -> bool:
    """Log into Indie Hackers and submit a product story/milestone."""
    if not IH_EMAIL or not IH_PASSWORD:
        print("⏩ Skipping Indie Hackers (no credentials set in .env).")
        return False

    page = await context.new_page()
    await page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

    try:
        print("🔐 Logging into Indie Hackers...")
        await page.goto("https://www.indiehackers.com/sign-in", timeout=45000)
        # New selectors found via browser tool
        await page.wait_for_selector("input.pw-sign-in__field--email", timeout=20000)
        await page.type("input.pw-sign-in__field--email", IH_EMAIL)
        await page.type("input.pw-sign-in__field--password", IH_PASSWORD)
        await page.click("button.pw-sign-in__button")
        
        # Wait for the login to be confirmed via UI element (avatar)
        try:
            await page.wait_for_selector(".user-section, .user-avatar, img.avatar", timeout=30000)
            print("   ✅ Logged into Indie Hackers!")
        except Exception:
            print("   ⚠️ Login element not found, continuing anyway...")
        
        await human_delay(3, 5)

        print("✍️ Submitting post to Indie Hackers (Community)...")
        # Go to the proper post creation page
        await page.goto("https://www.indiehackers.com/new-post", timeout=45000)
        
        # Click and type title
        await page.wait_for_selector(".thread-composer__title-input", timeout=25000)
        await page.fill(".thread-composer__title-input", post["title"])
        
        # Type into the Quill rich-text editor
        await page.wait_for_selector(".ql-editor", timeout=25000)
        await page.fill(".ql-editor", post["body"])
        await human_delay(2, 4)

        # Click the Submit button
        await page.click(".thread-composer__submit-button")
        await human_delay(4, 7)
        
        # Check for success (usually redirects to the post page)
        if "indiehackers.com/post/" in page.url or "indiehackers.com/thread/" in page.url:
            print("   ✅ Indie Hackers post submitted!")
            return True
        else:
            print(f"   ⚠️ IH post may not have submitted. Current URL: {page.url}")
            return False
    except Exception as e:
        print(f"❌ Indie Hackers posting error: {e}")
        return False
    finally:
        await page.close()

# ── Save post locally ─────────────────────────────────────────────────────────

def save_post_to_file(post: dict, platform: str):
    """Save the AI-generated post to a markdown file for reference."""
    os.makedirs("output", exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"output/hn_post_{platform}_{timestamp}.md"
    with open(filename, "w", encoding="utf-8") as f:
        f.write(f"# {post['title']}\n\n")
        f.write(f"**URL:** {post.get('url', '')}\n\n")
        f.write("---\n\n")
        f.write(post.get("body", ""))
    print(f"\n💾 Post saved locally: {filename}")

# ── Main ──────────────────────────────────────────────────────────────────────

async def run_hn_poster(platform: str = "both", headless: bool = False):
    print("=" * 60)
    print(f"  OmniAgent — HN & IH Poster ({'HEADLESS' if headless else 'VISIBLE'} MODE)")
    print("=" * 60)

    # Step 1: Find an unused title
    titles = SHOW_HN_TITLE_OPTIONS.copy()
    random.shuffle(titles)
    
    selected_title = None
    for t in titles:
        if not is_already_posted(t):
            selected_title = t
            break
            
    if not selected_title:
        print("⏩ All available titles have been posted recently. Skipping to avoid spam.")
        return

    # Step 2: Generate AI post with the selected title
    post = await generate_hn_post()
    if not post:
        print("❌ Failed to generate post content.")
        return
    
    # Overwrite the random title from generate_hn_post with our deduplicated one
    post["title"] = selected_title

    print(f"\n📝 Generated Post Title: {post['title']}")
    
    # Step 2: Save locally for reference 
    save_post_to_file(post, platform)

    # Step 3: Submit via browser automation
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(
            headless=headless,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"]
        )
        context = await browser.new_context(
            viewport={"width": 1366, "height": 768},
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
        )

        success_hn = False
        success_ih = False

        if platform in ["hn", "both"]:
            success_hn = await post_to_hackernews(context, post)
            if success_hn: mark_as_posted(post["title"])

        if platform in ["indie", "both"]:
            success_ih = await post_to_indiehackers(context, post)
            # Both platforms share the same title history check for simplicity here
            if success_ih and platform == "indie": mark_as_posted(post["title"])

        await browser.close()

    if success_hn or success_ih:
        print("\n🎉 Post published successfully!")
    else:
        print("\n⚠️ Post not submitted automatically. Check credentials or logs.")

    print("=" * 60)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="OmniAgent Hacker News Poster")
    parser.add_argument(
        "--platform",
        type=str,
        choices=["hn", "indie", "both"],
        default="both",
        help="Target platform: 'hn', 'indie', or 'both' (default)"
    )
    parser.add_argument("--headless", action="store_true", help="Run in background (silent)")
    args = parser.parse_args()
    
    try:
        # Default is visible for manual runs
        asyncio.run(run_hn_poster(platform=args.platform, headless=args.headless))
    except KeyboardInterrupt:
        print("\n👋 Poster stopped by user.")
