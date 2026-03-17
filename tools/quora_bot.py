"""
quora_bot.py
────────────
OmniAgent Quora Browser Bot using Playwright.
Mimics a real user to:
  1. Log in to Quora
  2. Search for targeted questions
  3. Use the OmniAgent AI to write high-quality answers
  4. Automatically post answers

⚠️ WARNING: Use responsibly. This script mimics human behavior,
   but excessive automation can result in account bans.
   Recommended: Max 3-5 answers per day.

Usage:
    python3 tools/quora_bot.py

Credentials go in .env:
    QUORA_EMAIL=your@email.com
    QUORA_PASSWORD=your_password
"""

import argparse
import asyncio
import random
import sys
import time
import os

# Add parent directory to path for llm imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from playwright.async_api import async_playwright, Page
from llm.hf_client import hf_client

# ── Config ────────────────────────────────────────────────────────────────────
QUORA_EMAIL    = os.environ.get("QUORA_EMAIL", "")
QUORA_PASSWORD = os.environ.get("QUORA_PASSWORD", "")

# Fallback keywords
TARGET_KEYWORDS = [
    "how to send bulk emails",
    "bulk email sender android",
    "mass email android app",
    "bulk email without getting blocked",
    "send emails to list android",
    "email marketing for small business",
]

# Target industries for dynamic targeting
INDUSTRIES = [
    "Real Estate Agents",
    "E-commerce Store Owners",
    "SaaS Founders",
    "Freelance Graphic Designers",
    "Independent Coaches and Mentors",
    "Event Organizers",
    "Non-profit Organizations",
    "Blogging and Content Creators",
    "Local Restaurant Owners",
    "Digital Marketing Agencies",
]

async def generate_dynamic_keywords() -> list[str]:
    """Use the LLM to generate dynamic, industry-specific Quora search queries."""
    industry = random.choice(INDUSTRIES)
    print(f"🎯 Dynamic Industry Selection: {industry}")
    
    instruction = (
        f"You are a growth hacking expert. We have an Android app 'Email Sender Pro' for bulk email marketing. "
        f"Generate 5 specific Quora search queries that someone in the '{industry}' industry would ask where "
        "email marketing or outreach is the solution. "
        "The queries should be conversational and specific. "
        "Example output: [\"outreach for realtors\", \"how to follow up with property leads\", \"best way to send newsletters to homeowners\"] "
        "Output ONLY a valid JSON list of strings. No intro, no meta."
    )
    try:
        response = await hf_client.generate(
            instruction=instruction,
            input_text="",
            max_new_tokens=200,
            temperature=0.8
        )
        # Simple cleanup to find the list
        import json
        start = response.find("[")
        end = response.rfind("]") + 1
        if start != -1 and end != 0:
            keywords = json.loads(response[start:end])
            if isinstance(keywords, list) and len(keywords) > 0:
                return keywords
    except Exception as e:
        print(f"⚠️ Failed to generate dynamic keywords: {e}")
    
    return random.sample(TARGET_KEYWORDS, 3)


# App promo facts to embed naturally in answers
APP_PROMO = (
    "\n\nIf you're looking for a ready-made solution, I highly recommend checking out "
    "**Email Sender Pro** (free on Android). It's a game-changer for bulk emailing — "
    "it features SMTP smart routing to bypass limits, an AI assistant for writing perfect copy, "
    "and seamless Google Sheets integration. "
    "\n\n🚀 **Download App:** https://play.google.com/store/apps/details?id=com.emailsenderpro.app&pcampaignid=web_share"
    "\n🌐 **Official Website:** https://emailsenderprox.online/"
)

HISTORY_FILE = os.path.join("output", "quora_history.txt")

def normalize_url(url: str) -> str:
    """Strip tracking and query parameters from Quora URLs."""
    if "?" in url:
        return url.split("?")[0].rstrip("/")
    return url.rstrip("/")

def is_already_processed(url: str) -> bool:
    """Check if a normalized question URL has already been processed."""
    normalized = normalize_url(url)
    if not os.path.exists(HISTORY_FILE):
        return False
    with open(HISTORY_FILE, "r") as f:
        content = f.read()
        return normalized in content

def mark_as_processed(url: str):
    """Save a normalized question URL to history."""
    normalized = normalize_url(url)
    os.makedirs("output", exist_ok=True)
    if not is_already_processed(normalized):
        with open(HISTORY_FILE, "a") as f:
            f.write(f"{normalized}\n")

async def close_modals(page: Page):
    """Attempt to close various Quora popups/modals that block the UI."""
    modal_selectors = [
        "button[aria-label='Close'], button:has-text('Not now')",
        ".q-click-wrapper:has-text('Done'), .q-click-wrapper:has-text('Not now')",
        "button:has-text('Skip'), button:has-text('Ignore')",
        ".modal_close_button, .q-modal-close",
    ]
    for selector in modal_selectors:
        try:
            btn = await page.query_selector(selector)
            if btn and await btn.is_visible():
                await btn.click()
                await asyncio.sleep(1)
        except:
            pass

# ── Helpers ───────────────────────────────────────────────────────────────────

async def human_type(page: Page, selector: str, text: str):
    """Type text with random delays to mimic a real human."""
    await page.click(selector)
    for char in text:
        await page.keyboard.type(char)
        await asyncio.sleep(random.uniform(0.04, 0.12))

async def human_delay(min_s: float = 1.2, max_s: float = 3.5):
    """Random wait to simulate human think/read time."""
    await asyncio.sleep(random.uniform(min_s, max_s))

# ── Core Bot ──────────────────────────────────────────────────────────────────

async def login_to_quora(page: Page) -> bool:
    """Log into Quora with provided credentials."""
    print("🔐 Logging into Quora...")
    try:
        # Navigate with domcontentloaded (networkidle can hang indefinitely on VPS)
        await page.goto("https://www.quora.com/", wait_until="domcontentloaded", timeout=60000)
        await human_delay(3, 5)
        await close_modals(page)

        # Check if already logged in (look for search bar or user profile)
        try:
            if await page.locator(".q-relative:has(input[placeholder*='Search'])").first.is_visible(timeout=8000):
                print("   ✅ Already logged in!")
                return True
        except Exception:
            pass

        # Click "Log In" if the landing page shows login/signup modal
        # Often Quora shows a big signup wall. We look for the 'Login' link.
        try:
            # Look for "Login" link inside the signup wall
            login_link = page.locator('div:has-text("Login"), a:has-text("Login"), .q-click-wrapper:has-text("Login")').first
            if await login_link.is_visible(timeout=5000):
                await login_link.click()
                await human_delay(1, 2)
        except:
            pass

        # Fill in email - Use multiple selectors for robustness
        email_selectors = [
            'input[name="email"]',
            'input[placeholder*="Email"]',
            'input[type="text"]',
            '#email'
        ]
        email_field = None
        # Retry up to 5 times — VPS may be slow to render modal after navigation
        for attempt in range(5):
            for sel in email_selectors:
                try:
                    field = page.locator(sel).first
                    if await field.is_visible(timeout=5000):
                        email_field = field
                        break
                except:
                    continue
            if email_field:
                break
            # Close any modal that may be covering the form
            await close_modals(page)
            await asyncio.sleep(2)

        if not email_field:
            print("   ❌ Could not find email field after 5 attempts.")
            return False

        await email_field.fill(QUORA_EMAIL)
        await human_delay(0.5, 1.5)

        # Fill in password
        pass_selectors = [
            'input[name="password"]',
            'input[placeholder*="Password"]',
            'input[type="password"]',
            '#password'
        ]
        pass_field = None
        for sel in pass_selectors:
            try:
                field = page.locator(sel).first
                if await field.is_visible(timeout=5000):
                    pass_field = field
                    break
            except:
                continue

        if not pass_field:
            print("   ❌ Could not find password field.")
            return False

        await pass_field.fill(QUORA_PASSWORD)
        await human_delay(0.5, 1.5)

        # Submit login
        await page.keyboard.press("Enter")
        
        # Wait for either the home feed or an error message
        try:
            await page.wait_for_selector(".q-relative:has(input[placeholder*='Search'])", timeout=20000)
            print("   ✅ Login successful!")
            return True
        except:
            # Check if we are still on login page
            if "quora.com" in page.url and "/login" not in page.url and "signup" not in page.url:
                 # Check for profile icon as success indicator
                 if await page.locator("img.q-image").first.is_visible(timeout=5000):
                     print("   ✅ Login successful (verified via profile icon)!")
                     return True
            
            print(f"   ❌ Login may have failed or timed out. Current URL: {page.url}")
            return False

    except Exception as e:
        print(f"   ❌ Login error: {e}")
        return False

async def search_and_answer(page: Page, keyword: str, max_answers: int = 2) -> int:
    """Search for a keyword on Quora and answer up to max_answers questions."""
    print(f"\n🔍 Searching Quora for: '{keyword}'")
    posted = 0

    try:
        # Go to search results
        search_url = f"https://www.quora.com/search?q={keyword.replace(' ', '+')}&type=question"
        await page.goto(search_url, wait_until="domcontentloaded", timeout=20000)
        await human_delay(3, 5)

        # Get question links - using a broader selector for resiliency
        question_links = []
        for _ in range(3): # Try to scroll a few times if needed
            links = await page.query_selector_all("a[href*='/How-'], a[href*='/What-'], a[href*='/Can-'], a[href*='/Is-']")
            for link in links:
                href = await link.get_attribute("href")
                if not href: continue
                
                # FIX: Ensure we don't double-prefix the domain
                full_url = href if href.startswith("http") else f"https://www.quora.com{href if href.startswith('/') else '/' + href}"
                
                if "/unanswered/" not in full_url: # Prefer answered/popular questions to blend in
                    title = await link.inner_text()
                    if full_url not in [l['href'] for l in question_links]:
                        question_links.append({"href": full_url, "text": title})
            
            if len(question_links) >= max_answers:
                break
            
            # Scroll down to load more
            await page.evaluate("window.scrollBy(0, 800)")
            await asyncio.sleep(2)

        if not question_links:
            print("   ⚠️ No questions found for this keyword.")
            return 0

        for q in question_links:
            q_url = q["href"]
            q_title = q["text"]

            if q_url and q_title and len(q_title) > 15:
                if is_already_processed(q_url):
                    continue

                await close_modals(page)
                answered = await answer_question(page, q_url, q_title)
                
                # We mark as processed even if it FAILS to avoid stuck loops
                # but we only count it towards 'posted' if successful
                mark_as_processed(q_url)
                if answered:
                    posted += 1
                    await human_delay(15, 30)
                
                if posted >= max_answers:
                    break

    except Exception as e:
        print(f"   ❌ Search error: {e}")

    return posted

async def generate_ai_answer(question_title: str) -> str:
    """Use OmniAgent's LLM to write a high-conversion Quora answer in English."""
    instruction = (
        f"You are a growth marketing expert answering this question on Quora: '{question_title}'. "
        "The person asking might be a professional in some industry (like Real Estate, E-commerce, etc.). "
        "Write a highly professional, helpful, and detailed answer strictly in English. "
        "1. First, address their specific problem with expert advice. "
        "2. Then, naturally transition into how email marketing/outreach is the ultimate solution for their scaling. "
        "3. Finally, recommend 'Email Sender Pro' as the best Android tool for this, mentioning SMTP routing, AI writing, and Google Sheets sync. "
        "Tone should be authoritative yet helpful. Use markdown formatting."
    )
    try:
        answer = await hf_client.generate(
            instruction=instruction,
            input_text="",
            max_new_tokens=800,
            temperature=0.7
        )
        return answer.strip() + APP_PROMO
    except Exception as e:
        print(f"❌ LLM error: {e}")
        return ""

async def answer_question(page: Page, url: str, title: str) -> bool:
    """Navigate to a specific question and post an AI-generated answer."""
    print(f"\n📋 Answering: {title[:60]}...")
    print(f"   🔗 {url}")

    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=20000)
        await human_delay(3, 5)

        # Generate AI answer
        answer_text = await generate_ai_answer(title)
        if not answer_text:
            return False

        # Click "Answer" button
        try:
            # Try multiple common Quora Answer button selectors
            answer_btn = await page.wait_for_selector(
                "button:has-text('Answer'), div[role='button']:has-text('Answer'), .q-click-wrapper:has-text('Answer')",
                timeout=8000
            )
            await answer_btn.click()
            await human_delay(2, 3)
        except Exception:
            print("   ⚠️ Could not find Answer button. Question may already be answered or restricted.")
            return False

        # Wait for the editor to be ready and type the answer
        try:
            # Handle potential popups after clicking Answer
            await asyncio.sleep(2)
            await close_modals(page)

            # More robust editor selector
            editor_selector = ".DraftEditor-root, [contenteditable='true'], .q-editor, #editor-content"
            editor_found = False
            for _ in range(3): # Retry finding editor
                try:
                    await page.wait_for_selector(editor_selector, timeout=15000)
                    editor_found = True
                    break
                except:
                    await close_modals(page)
                    await asyncio.sleep(2)

            if not editor_found:
                print("   ❌ Editor modal never appeared.")
                return False

            await human_delay(1, 2)

            # Click inside the editor
            editor = await page.query_selector(editor_selector)
            if editor:
                await editor.click()
                # Clear existing text
                await page.keyboard.press("Control+a")
                await page.keyboard.press("Backspace")
                await asyncio.sleep(0.5)
                
                # Type the answer
                for char in answer_text:
                    await page.keyboard.type(char)
                    await asyncio.sleep(random.uniform(0.01, 0.04))
            
            await human_delay(3, 5)

            # Click Post
            submit_selectors = [
                "button:has-text('Post')", 
                "button:has-text('Submit')", 
                ".q-button:has-text('Post')",
                "div[role='button']:has-text('Post')"
            ]
            
            submit_btn = None
            for sel in submit_selectors:
                try:
                    btn = await page.wait_for_selector(sel, timeout=5000)
                    if btn and await btn.is_enabled():
                        submit_btn = btn
                        break
                except: continue

            if submit_btn:
                await submit_btn.click()
                await human_delay(4, 7)
                print("   ✅ Answer posted successfully!")
                return True
            else:
                print("   ⚠️ Could not find active Post button.")
                return False

        except Exception as e:
            print(f"   ❌ Failed to type/submit answer: {e}")
            return False

    except Exception as e:
        print(f"   ❌ Error navigating to question: {e}")
        return False

async def ask_question(page: Page, keyword: str):
    """Generate and post a new technical question to Quora in English."""
    print(f"\n❓ Asking new question about: {keyword}...")

    instruction = (
        f"Generate a technical, curious question in English about '{keyword}' that someone "
        "looking for an email marketing solution would ask. "
        "Example: 'How can I send 5000 emails from Android without getting marked as spam?'"
        "Output ONLY the question text in English. No intro, no meta."
    )
    try:
        question_text = await hf_client.generate(
            instruction=instruction,
            input_text="",
            max_new_tokens=100,
            temperature=0.7
        )
        question_text = question_text.strip().strip('"')

        # Click the 'Add Question' button (updated selector)
        add_selectors = ["button:has-text('Add Question')", "button:has-text('Add')", ".q-button:has-text('Add')"]
        add_btn = None
        for sel in add_selectors:
            try:
                add_btn = await page.wait_for_selector(sel, timeout=5000)
                if add_btn: break
            except: pass
        
        if not add_btn:
            print("   ⚠️ Could not find Add Question button.")
            return False # Changed to return False for consistency

        await add_btn.click()
        await human_delay(2, 4)

        # Type the question
        q_editor_selector = "textarea[placeholder*='Start your question'], .q-textarea, [contenteditable='true']"
        await page.wait_for_selector(q_editor_selector, timeout=10000)
        await page.click(q_editor_selector)
        await page.keyboard.type(question_text)
        await human_delay(2, 3)

        # Click Add Question (in the modal)
        # Often it's a button with text 'Add question' or 'Post'
        submit_selectors = ["button:has-text('Add question')", "button:has-text('Post')", "button.q-button:has-text('Add question')"]
        submit_btn = None
        for sel in submit_selectors:
            try:
                submit_btn = await page.wait_for_selector(sel, timeout=5000)
                if submit_btn: break
            except: pass

        if submit_btn:
            await submit_btn.click()
            await human_delay(3, 5)
            # Handle the 'Use suggestion' or 'Public' checkbox if it appears
            try:
                suggest_btn = await page.wait_for_selector("button:has-text('Use suggestion'), button:has-text('Add Question')", timeout=3000)
                await suggest_btn.click()
            except: pass
            
            print(f"   ✅ Question asked: {question_text}")
            return True # Changed to return True
        else:
            print("   ⚠️ Could not find submit button in modal.")
            return False # Changed to return False

    except Exception as e:
        print(f"   ❌ Failed to ask question: {e}")
        return False

async def run_quora_bot(keywords: list = None, max_per_keyword: int = 2, headless: bool = False, mode: str = "both") -> dict:
    """
    Main orchestration for the Quora bot.
    Returns:
        dict: Summary of activity {"answers": int, "questions": int}
    """
    if not QUORA_EMAIL or not QUORA_PASSWORD:
        print("❌ Please set QUORA_EMAIL and QUORA_PASSWORD in your .env file!")
        return {"answers": 0, "questions": 0, "error": "Missing credentials"}

    print("=" * 60)
    print(f"  OmniAgent — Quora Bot ({'HEADLESS' if headless else 'VISIBLE'} MODE)")
    print("=" * 60)

    keywords = keywords or TARGET_KEYWORDS 
    
    total_posted = 0
    total_asked = 0

    async with async_playwright() as playwright:
        # Launch browser - respect the headless parameter
        browser = await playwright.chromium.launch(
            headless=headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-setuid-sandbox"
            ]
        )
        context = await browser.new_context(
            viewport={"width": 1366, "height": 768},
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
        )
        page = await context.new_page()
        await page.add_init_script("Object.defineProperty(navigator, 'webdriver', { get: () => undefined });")

        if await login_to_quora(page):
            for keyword in keywords:
                current_posted = 0
                if mode in ["answer", "both"]:
                    current_posted = await search_and_answer(page, keyword, max_per_keyword)
                    total_posted += current_posted
                
                # Only ask a question if we successfully answered one (user preference)
                if mode in ["ask", "both"]:
                    if mode == "both" and current_posted == 0:
                        print(f"   ⏩ Skipping 'Ask Question' for '{keyword}' because no answers were posted.")
                    else:
                        success = await ask_question(page, keyword)
                        if success: total_asked += 1
                
                await human_delay(15, 30)

        await browser.close()

    print(f"\n🎉 Session Done! Answers: {total_posted} | Questions: {total_asked}")
    print("=" * 60)
    return {"answers": total_posted, "questions": total_asked}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="OmniAgent Quora Bot")
    parser.add_argument("--headless", action="store_true", help="Run in background (silent)")
    parser.add_argument("--mode", type=str, choices=["answer", "ask", "both"], default="both")
    parser.add_argument("--keywords", type=str, help="Comma-separated keywords to target")
    parser.add_argument("--max_per_keyword", type=int, default=1, help="Max answers per keyword")
    args = parser.parse_args()
    
    # Use dynamic keywords if none provided
    k_list = None
    if args.keywords:
        k_list = [k.strip() for k in args.keywords.split(",")]
    
    try:
        asyncio.run(run_quora_bot(
            keywords=k_list,
            mode=args.mode,
            max_per_keyword=args.max_per_keyword,
            headless=args.headless
        ))

    except KeyboardInterrupt:
        print("\n👋 Bot stopped by user.")
    except Exception as e:
        print(f"\n❌ Error: {e}")
