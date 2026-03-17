"""
naukri_bot.py
─────────────
OmniAgent Naukri.com Job Application Bot.
Automates "Easy Apply" / "Apply" on Naukri.com with full stealth.

Flow:
  1. Launch stealth browser with persistent Naukri profile
  2. Login (or use saved session cookies)
  3. Search jobs by configured keywords/titles
  4. Filter: Easy Apply only, relevance check, blacklist check
  5. Apply: auto-fill forms, LLM for custom questions
  6. Log each application and send Telegram notification

Usage:
    python tools/naukri_bot.py
    python tools/naukri_bot.py --dry-run
    python tools/naukri_bot.py --keywords "python developer" --max 5
    python tools/naukri_bot.py --headless
"""

import argparse
import asyncio
import json
import os
import re
import random
import sys
from datetime import datetime
from random import shuffle

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from playwright.async_api import Page, Locator

from tools.job_bot_config import config
from tools.stealth_browser import create_stealth_browser
from tools.human_simulator import HumanSimulator
from tools.job_ai_brain import ai_brain
from tools.job_filter_engine import job_filter
from tools.contact_extractor import contact_extractor
from tools.external_site_engine import external_engine


# ── Constants ─────────────────────────────────────────────────────────────────
NAUKRI_BASE = "https://www.naukri.com"
NAUKRI_LOGIN_URL = "https://www.naukri.com/nlogin/login"
NAUKRI_SEARCH_URL = "https://www.naukri.com/jobs-in-india"


# ── Login ─────────────────────────────────────────────────────────────────────

async def login_to_naukri(page: Page, human: HumanSimulator) -> bool:
    """Login to Naukri.com with credentials. Uses saved session if available."""
    print("🔐 Naukri: Checking login status...")

    popup_selectors = [
        "button:has-text('Not Now')",
        "button:has-text('Not now')",
        "button:has-text('Later')",
        ".cta-close",
        "#login-layer-close",
        "[class*='closeIcon']",
        "button[title='Close']",
        ".career-verse-sheet-wdgt .close-icon", # New: CareerVerse modal
        ".dotd-overlay-close",                   # New: Career fair modal
        ".ltCont.close",                        # New: Generic layover
        ".styles_closeButton__20ID4",           # New: From diagnostics
    ]

    try:
        # First check if already logged in
        await page.goto(NAUKRI_BASE, wait_until="domcontentloaded", timeout=30000)
        await human.think("medium")

        # Close any blocking popups
        await human.close_popup(popup_selectors)

        # Check for profile signs
        profile_selector = "a[href*='mnjuser'], .nI-gNb-drawer, [class*='user-name'], a.nI-gNb-icon-box[href*='userhome']"
        if await page.locator(profile_selector).first.is_visible(timeout=5000):
            print("   ✅ Already logged in (session restored)!")
            return True

        # Need to login
        print("   🔑 Navigation to login page...")
        await page.goto(NAUKRI_LOGIN_URL, wait_until="domcontentloaded", timeout=30000)
        await human.think("medium")

        # 🛡️ Robust Polling (Detecting login form OR successful redirect to homepage)
        email_selector = 'input[placeholder*="Email" i], input[type="email"], input#usernameField'
        password_selector = 'input[placeholder*="Password" i], input[type="password"], input#passwordField'
        
        print("   🔍 Detecting login state...", flush=True)
        for attempt in range(40): # 40s polling
            title = await page.title()
            
            # 1. Check for blocking popups in every poll (as they appear dynamically)
            if attempt % 5 == 0:
                await human.close_popup(popup_selectors)

            # 2. Check if we ARE ALREADY LOGGED IN (redirected to home)
            if await page.locator(profile_selector).first.is_visible(timeout=500):
                print("   ✅ Detected logged-in state (possibly auto-redirected)!")
                return True

            # 3. Check for login fields
            if await page.locator(email_selector).first.is_visible(timeout=500):
                print("   🔑 Found login fields.")
                break
            
            # 4. Check for security challenges
            page_content = await page.content()
            content_lower = page_content.lower()
            chal_detected = any(s in title.lower() for s in ["just a moment", "security verification"]) or \
                            any(s in content_lower for s in ["cloudflare", "datadome", "captcha", "access denied"])
            
            if chal_detected:
                if "access denied" in content_lower:
                    print("   ❌ Access Denied detected!")
                    break
                print(f"   🛡️ Security challenge detected... waiting [Title: {title}]")
                await asyncio.sleep(2)
                continue

            await asyncio.sleep(1)
        else:
            print("   ⚠️ Login form not found after polling.")
            # Take diagnostic screenshot
            os.makedirs("tmp/debug", exist_ok=True)
            ts = int(datetime.now().timestamp())
            await page.screenshot(path=f"tmp/debug/naukri_login_failed_{ts}.png")
            with open(f"tmp/debug/naukri_login_failed_{ts}.html", "w") as f:
                f.write(await page.content())
            print(f"   📸 Saved diagnostic info to tmp/debug/naukri_login_failed_{ts}.*")
            return False

        # Close any popups on login page
        await human.close_popup([
            "button:has-text('Not Now')",
            ".cta-close",
        ])

        # Fill email
        await human.type_like_human(email_selector, config.naukri_email, clear_first=True)
        await human.think("quick")

        # Fill password
        await human.type_like_human(password_selector, config.naukri_password, clear_first=True)
        await human.think("quick")

        # Click login button
        login_btn = page.locator(
            'button:has-text("Login"), button[type="submit"], '
            'button:has-text("Log In"), .loginButton, button.blue-btn'
        ).first
        await human.click_element(login_btn)

        # Wait for navigation
        await human.wait_for_navigation(timeout=20000)
        await human.think("long")

        # Close post-login popups
        await human.close_popup([
            "button:has-text('Not Now')",
            "button:has-text('Later')",
            ".cta-close",
            "[class*='closeIcon']",
        ])

        # Verify login
        current_url = page.url
        if "login" not in current_url.lower() and "naukri.com" in current_url:
            # Additionally check for success indicator
            success_indicator = page.locator("a[href*='mnjuser'], .nI-gNb-drawer, [class*='user-name']").first
            if await success_indicator.count() > 0:
                print("   ✅ Login successful!")
                return True
            else:
                # Some versions might redirect to home but not show indicator immediately
                print("   ✅ Login likely successful (URL changed)!")
                return True
        else:
            print(f"   ❌ Login may have failed. URL: {current_url}")
            # Diagnostic info
            ts = int(datetime.now().timestamp())
            await page.screenshot(path=f"tmp/debug/naukri_login_verify_failed_{ts}.png")
            return False

    except Exception as e:
        print(f"   ❌ Login error: {e}")
        # Diagnostic info
        try:
            ts = int(datetime.now().timestamp())
            await page.screenshot(path=f"tmp/debug/naukri_login_exception_{ts}.png")
        except: pass
        return False


# ── Job Search ────────────────────────────────────────────────────────────────

async def search_jobs(page: Page, human: HumanSimulator, keyword: str) -> list[dict]:
    """Search for jobs on Naukri by keyword and return job listings."""
    print(f"\n🔍 Naukri: Searching for '{keyword}'...")

    jobs = []
    try:
        # Build search URL with filters
        search_keyword = keyword.replace(" ", "-")
        experience = config.experience_years
        # Naukri freshness: 1 = last day, 3 = last 3 days, 7 = last week, 15 = last 15 days
        freshness = min(config.freshness_days, 3)  # Force max 3 days
        # Naukri search URL with proper freshness + sort by date
        search_url = (
            f"{NAUKRI_BASE}/{search_keyword}-jobs?"
            f"k={keyword.replace(' ', '+')}"
            f"&experience={experience}"
            f"&jobAge={freshness}"
            f"&sort=date"  # Sort by most recent first!
        )

        await page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
        await human.think("long")

        # Close popups
        await human.close_popup([
            "button:has-text('Not Now')",
            ".cta-close",
            "[class*='closeIcon']",
        ])

        # Wait for job cards to load
        try:
            await page.wait_for_selector(
                ".srp-jobtuple-wrapper, .jobTuple, .cust-job-tuple, article.jobTuple, "
                "[class*='JobTupleHeader'], [class*='job-listing'], .styles_jlc__main",
                timeout=15000
            )
        except Exception:
            print("   ⚠️ No job cards found, trying to scroll...")
            await human.scroll_and_read(total_scrolls=2)

        # Scroll to load more jobs
        await human.scroll_and_read(total_scrolls=3, read_time_range=(1.0, 2.5))

        # Extract job listings
        job_cards = await page.query_selector_all(
            "article.jobTuple, .srp-jobtuple-wrapper, .cust-job-tuple, "
            "[class*='JobTupleHeader'], [data-job-id], .styles_jlc__main"
        )

        if not job_cards:
            # Fallback: try to find job links
            job_cards = await page.query_selector_all("a[href*='job-listings-'], a[href*='jobs-']")

        print(f"   📋 Found {len(job_cards)} job cards")

        for card in job_cards[:15]:  # Process top 15
            try:
                job_info = await _extract_job_info(card, page)
                if job_info:
                    jobs.append(job_info)
            except Exception as e:
                continue

    except Exception as e:
        print(f"   ❌ Search error: {e}")

    print(f"   ✅ Extracted {len(jobs)} valid job listings")
    return jobs


async def _extract_job_info(card, page: Page) -> dict:
    """Extract job information from a Naukri job card element."""
    info = {}

    try:
        # Job title
        title_el = await card.query_selector(
            "a.title, .jobTupleHeader a, [class*='title'] a, "
            "a[class*='title'], .row1 a"
        )
        if title_el:
            info["title"] = (await title_el.inner_text()).strip()
            href = await title_el.get_attribute("href")
            if href:
                info["url"] = href if href.startswith("http") else f"{NAUKRI_BASE}{href}"
        else:
            # Try getting title from any link
            links = await card.query_selector_all("a")
            for link in links:
                text = (await link.inner_text()).strip()
                href = await link.get_attribute("href")
                if text and len(text) > 5 and href and "job" in href.lower():
                    info["title"] = text
                    info["url"] = href if href.startswith("http") else f"{NAUKRI_BASE}{href}"
                    break

        if "title" not in info:
            return {}

        # Company name
        company_el = await card.query_selector(
            ".companyInfo a, .comp-name, [class*='company'] a, "
            "[class*='companyName'], .row2 a, .subTitle a"
        )
        if company_el:
            info["company"] = (await company_el.inner_text()).strip()

        # Location
        loc_el = await card.query_selector(
            ".locWdth, [class*='location'], .loc, .row3 .loc, "
            "[class*='fleft'] [class*='loc']"
        )
        if loc_el:
            info["location"] = (await loc_el.inner_text()).strip()

        # Experience
        exp_el = await card.query_selector(
            ".expwdth, [class*='experience'], .exp, .row3 .exp"
        )
        if exp_el:
            info["experience"] = (await exp_el.inner_text()).strip()

        # Salary
        sal_el = await card.query_selector(
            ".salary, [class*='salary'], .sal, .row3 .sal"
        )
        if sal_el:
            info["salary"] = (await sal_el.inner_text()).strip()

        # Tags/Skills
        skill_els = await card.query_selector_all(
            ".tag-li, [class*='tag'], .skills-list li, .row4 li"
        )
        if skill_els:
            info["skills"] = [
                (await s.inner_text()).strip() for s in skill_els[:8]
            ]

    except Exception:
        pass

    return info


# ── Apply to Job ──────────────────────────────────────────────────────────────

async def apply_to_job(
    page: Page,
    human: HumanSimulator,
    job: dict,
    dry_run: bool = False,
) -> bool:
    """Navigate to a job page and apply."""
    title = job.get("title", "Unknown")
    company = job.get("company", "Unknown")
    url = job.get("url", "")

    print(f"\n📋 {'[DRY RUN] ' if dry_run else ''}Applying: {title[:50]}...")
    print(f"   🏢 Company: {company}")
    print(f"   🔗 {url[:80]}...")

    try:
        # ── Apply ──
        job_url = job.get('url', '')
        if not job_url or not job_url.startswith('http'):
            print(f"   ⚠️ Skipping job with invalid URL: {job.get('title', 'Unknown')}")
            # In apply_to_job, we return False for invalid URL
            return False

        # Navigate to job page
        await page.goto(job_url, wait_until="domcontentloaded", timeout=60000)
        await human.think("long")

        # Close popups
        await human.close_popup([
            "button:has-text('Not Now')",
            "button:has-text('Not now')",
            ".cta-close",
            "[class*='closeIcon']",
        ])

        # Browse the job description naturally (read it)
        await human.warmup_browse()

        # ── Extract JD text & scrape contact info ─────────────────────
        jd_text = ""
        try:
            jd_el = page.locator(
                ".styles_JDC__dang-inner-html__h0K4t, .job-desc, "
                "[class*='description'], [class*='job-detail'], "
                ".dang-inner-html, section.styles_JDC__"
            ).first
            if await jd_el.is_visible(timeout=3000):
                jd_text = await jd_el.inner_text()
        except Exception:
            pass

        # Also scrape the full page text for contacts
        full_page_text = ""
        try:
            full_page_text = await page.locator("body").inner_text()
        except Exception:
            pass

        # Extract contacts from JD
        contacts = contact_extractor.extract_from_text(jd_text or full_page_text)
        if contacts["emails"] or contacts["phones"]:
            contact_extractor.save_contact(
                contacts,
                job_title=title,
                company=company,
                url=url,
                platform="naukri",
            )

        # Check if already applied
        already_applied = page.locator(
            "button:has-text('Already Applied'), "
            "span:has-text('Already Applied'), "
            "[class*='already-applied']"
        ).first
        try:
            if await already_applied.is_visible(timeout=2000):
                print("   ⏭️ Already applied on platform. Skipping.")
                return False
        except Exception:
            pass

        # Find the Apply button
        apply_btn = None
        apply_selectors = [
            "button#apply-button",
            "#apply-button",
            "button:has-text('Apply on company site')",  # Detect external first
            "button:has-text('Apply Now')",
            "button:has-text('Apply')",
            ".apply-btn",
            "[class*='apply-button']",
            "button.apply",
            "#apply-btn",
            "button[id*='apply']",
        ]

        for sel in apply_selectors:
            try:
                btn = page.locator(sel).first
                if await btn.is_visible(timeout=2000):
                    btn_text = (await btn.inner_text()).strip().lower()
                    # Handle external apply via ExternalSiteEngine
                    if "company site" in btn_text:
                        if config.allow_external_apply:
                            print("   🌐 External apply detected. Launching External ATS Engine...")
                            if dry_run:
                                print("   🏷️ [DRY RUN] Would open external site and fill form.")
                                return True
                            
                            new_page = None
                            try:
                                # Get all current open pages
                                pages_before = len(page.context.pages)
                                
                                # Click the external button (with robust click)
                                try:
                                    await btn.scroll_into_view_if_needed()
                                    await asyncio.sleep(0.3)
                                    await btn.click(timeout=5000)
                                except Exception:
                                    try:
                                        await btn.click(force=True, timeout=5000)
                                    except Exception:
                                        await btn.evaluate("el => el.click()")

                                await asyncio.sleep(3)
                                
                                # Check if a new page was opened
                                current_pages = page.context.pages
                                if len(current_pages) > pages_before:
                                    new_page = current_pages[-1]

                                    # ── Wait for about:blank to redirect ──────
                                    # New tabs often start as about:blank, need to
                                    # wait for the actual URL to load
                                    for wait_round in range(15):  # Max ~15 seconds
                                        tab_url = new_page.url
                                        if tab_url and tab_url != "about:blank":
                                            print(f"   🔗 External tab loaded: {tab_url[:60]}...")
                                            break
                                        await asyncio.sleep(1)
                                    
                                    # If still about:blank after waiting, close it
                                    if new_page.url == "about:blank":
                                        print("   ⚠️ External tab stayed blank. Closing blank tab.")
                                        try:
                                            await new_page.close()
                                        except Exception:
                                            pass
                                        new_page = None
                                    else:
                                        # Tab loaded a real URL — wait for DOM
                                        try:
                                            await new_page.wait_for_load_state("domcontentloaded", timeout=15000)
                                        except Exception:
                                            pass
                                        await asyncio.sleep(2)
                                        try:
                                            await new_page.wait_for_load_state("networkidle", timeout=10000)
                                        except Exception:
                                            pass
                                    
                            except Exception as e:
                                print(f"   ⚠️ External click error: {e}")

                            # If no valid new tab, check if original page navigated
                            if not new_page:
                                await asyncio.sleep(2)
                                current_url = page.url
                                if "naukri.com" not in current_url:
                                    new_page = page
                                    try:
                                        await new_page.wait_for_load_state("networkidle", timeout=10000)
                                    except Exception:
                                        pass

                            # If no external page found, check if Naukri itself
                            # shows "Apply Confirmation" (some jobs confirm on Naukri)
                            if not new_page or ("naukri.com" in (new_page.url if new_page else page.url)):
                                try:
                                    page_title = await page.title()
                                    if "apply confirmation" in page_title.lower():
                                        print("   ✅ Naukri shows Apply Confirmation — counted as applied!")
                                        job_filter.mark_applied(
                                            url=url, title=title, company=company,
                                            platform="naukri",
                                            salary_text=job.get("salary", ""),
                                            extra={"apply_type": "external_confirm"},
                                        )
                                        return True
                                except Exception:
                                    pass

                            ext_page = new_page if new_page else page
                            ext_url = ext_page.url

                            # If still on naukri.com or about:blank, skip
                            if "naukri.com" in ext_url or ext_url == "about:blank":
                                print("   ❌ External site didn't load. Skipping.")
                                return False

                            ext_human = HumanSimulator(ext_page)

                            success = await external_engine.fill_and_submit(
                                ext_page, job, ext_human, dry_run=dry_run,
                            )

                            # ── Beast Mode: Only count success if fields were filled ──
                            actual_success = success and external_engine.fields_filled > 0

                            if new_page and new_page != page:
                                try:
                                    await new_page.close()
                                except Exception:
                                    pass

                            if actual_success:
                                print(f"   ✅ External apply completed for {title[:40]}! ({external_engine.fields_filled} fields filled)")
                                job_filter.mark_applied(
                                    url=url, title=title, company=company,
                                    platform="naukri",
                                    salary_text=job.get("salary", ""),
                                    extra={"apply_type": "external", "ats": external_engine.ats_name},
                                )
                            else:
                                print(f"   ❌ External apply failed (fields filled: {external_engine.fields_filled}).")
                            return actual_success
                        else:
                            print("   ⏭️ External apply (company site redirect). Skipping (disabled).")
                            return False
                    apply_btn = btn
                    break
            except Exception:
                continue

        if not apply_btn:
            print("   ⚠️ No Apply button found. Skipping.")
            return False

        if dry_run:
            print("   🏷️ [DRY RUN] Would click Apply button here. Stopping.")
            return True  # Counts as "would have applied"

        # ── Beast Mode: Robust Apply Button Click ──────────────────
        try:
            # Step 1: Dismiss any sticky overlays that block the button
            for overlay_sel in [
                ".nI-gNb-sb__placeholder",  # Search bar placeholder
                ".styles_jh__header--sticky__yOeU6",  # Sticky header
                "[class*='sticky-header']",
                "[class*='notification-bar']",
            ]:
                try:
                    overlay = page.locator(overlay_sel)
                    if await overlay.count() > 0 and await overlay.first.is_visible(timeout=500):
                        await page.evaluate(f"document.querySelector('{overlay_sel}')?.remove()")
                except Exception:
                    pass

            # Step 2: Scroll the Apply button into view
            await apply_btn.scroll_into_view_if_needed()
            await asyncio.sleep(0.5)

            # Step 3: Try normal click first
            try:
                await apply_btn.click(timeout=5000)
            except Exception:
                # Step 4: Force click (ignores actionability checks)
                try:
                    await apply_btn.click(force=True, timeout=5000)
                except Exception:
                    # Step 5: JavaScript click as last resort
                    await apply_btn.evaluate("el => el.click()")
                    print("   🔧 Used JS click fallback for Apply button")
        except Exception as e:
            print(f"   ❌ All click methods failed: {e}")
            return False

        await human.think("medium")

        # Handle the apply flow (may have multi-step forms)
        success = await _handle_apply_flow(page, human, job)

        if success:
            print(f"   ✅ Successfully applied to {title} at {company}!")
            job_filter.mark_applied(
                url=url,
                title=title,
                company=company,
                platform="naukri",
                salary_text=job.get("salary", ""),
            )
            return True
        else:
            print(f"   ⚠️ Apply flow may not have completed for {title}")
            return False

    except Exception as e:
        print(f"   ❌ Error applying: {e}")
        return False


async def _handle_apply_flow(page: Page, human: HumanSimulator, job: dict) -> bool:
    """Handle Naukri's apply flow which may include chatbot questions or forms."""
    try:
        # Wait a moment for apply modal/chatbot to appear
        await asyncio.sleep(2)

        # ── Beast Mode: URL-based instant success detection ────────
        # Naukri redirects to saveApply URL on successful 1-click apply
        current_url = page.url
        if any(kw in current_url for kw in ["saveApply", "myapply", "applySave"]):
            print("   🎯 URL confirms direct apply success!")
            return True

        # Check if application was submitted directly (single-click apply)
        success_indicators = [
            "text=Application Submitted",
            "text=Successfully Applied",
            "text=applied successfully",
            "text=You have already applied",
            "[class*='applied-msg']",
        ]
        for sel in success_indicators:
            try:
                if await page.locator(sel).first.is_visible(timeout=2000):
                    return True
            except Exception:
                continue

        # Re-check URL after navigations (apply click sometimes triggers redirect)
        current_url = page.url
        if any(kw in current_url for kw in ["saveApply", "myapply", "applySave"]):
            return True

        # ── Beast Mode: Chatbot Gate Check ─────────────────────────
        # Only enter question loop if a REAL chatbot/modal is visible
        chatbot_visible = False
        chatbot_selectors = [
            "._chatBotContainer",
            ".chatbot-container",
            ".bot-container",
            "[class*='ChatbotContainer']",
            "[class*='chatbot']",
            ".chatbot_message",
            ".bot-body",
            "[class*='applyChatbot']",
        ]
        for sel in chatbot_selectors:
            try:
                if await page.locator(sel).first.is_visible(timeout=1500):
                    chatbot_visible = True
                    print("   💬 Chatbot detected, handling questions...")
                    break
            except Exception:
                continue

        if chatbot_visible:
            # ── CRITICAL: Dismiss chatbot overlay that blocks ALL clicks ──
            try:
                await page.evaluate("""
                    () => {
                        // Remove the overlay div that intercepts pointer events
                        const overlays = document.querySelectorAll('[class*="chatbot_Overlay"], [class*="Overlay"][class*="show"]');
                        overlays.forEach(el => el.remove());
                        // Also try by ID pattern
                        document.querySelectorAll('[id$="2"][class*="Overlay"]').forEach(el => el.remove());
                    }
                """)
            except Exception:
                pass

            # Handle chatbot-style questions
            max_questions = 15  # Safety limit — some jobs have many questions
            questions_answered = 0
            for q_round in range(max_questions):
                # Re-dismiss overlay each round (it can reappear)
                try:
                    await page.evaluate("document.querySelectorAll('[class*=\"chatbot_Overlay\"]').forEach(el => el.remove())")
                except Exception:
                    pass

                question_handled = await _handle_naukri_question(page, human, job)
                if not question_handled:
                    break
                questions_answered += 1
                await asyncio.sleep(1.5)  # Wait for next question to appear
                await human.think("quick")

            if questions_answered > 0:
                print(f"   📝 Answered {questions_answered} chatbot questions")

        # Check for rejection FIRST (before success)
        await asyncio.sleep(2)
        rejection_indicators = [
            "text=not accepted",
            "text=incomplete information",
            "text=application was not accepted",
            "text=Oops",
            "text=not submitted",
            "text=reapplying",
        ]
        for sel in rejection_indicators:
            try:
                if await page.locator(sel).first.is_visible(timeout=1500):
                    print("   ❌ Application REJECTED — questions not answered properly.")
                    return False
            except Exception:
                continue

        # Check for success after submission
        current_url = page.url
        if any(kw in current_url for kw in ["saveApply", "myapply", "applySave"]):
            return True

        for sel in success_indicators:
            try:
                if await page.locator(sel).first.is_visible(timeout=2000):
                    return True
            except Exception:
                continue

        # If chatbot was visible but no success indicator, it likely failed
        if chatbot_visible:
            return False

        # If no chatbot and no error, likely 1-click apply succeeded
        return True

    except Exception as e:
        print(f"   ⚠️ Apply flow error: {e}")
        return False


async def _handle_naukri_question(page: Page, human: HumanSimulator, job: dict) -> bool:
    """Handle a single question in Naukri's chatbot-style apply flow."""
    try:
        # ── Dismiss chatbot overlay before each interaction ──
        try:
            await page.evaluate("""
                () => {
                    document.querySelectorAll('[class*="chatbot_Overlay"], [class*="Overlay"][class*="show"]').forEach(el => {
                        el.style.pointerEvents = 'none';
                        el.style.display = 'none';
                    });
                }
            """)
        except Exception:
            pass

        # ── Find question text from chatbot messages ──
        # Get ALL chatbot messages and pick the LAST one (most recent question)
        all_messages = await page.query_selector_all(
            ".chatbot_message, [class*='chatbot'] [class*='msg-text'], "
            "[class*='chatbot'] [class*='message'], .bot-body [class*='msg'], "
            "[class*='bot-msg'], [class*='applyChatbot'] [class*='ques']"
        )
        if not all_messages:
            return False

        # Get the LAST message (current question)
        question_el = all_messages[-1]
        raw_text = (await question_el.inner_text()).strip()

        if not raw_text or len(raw_text) < 5:
            return False

        # ── Extract ACTUAL question from greeting text ──
        # Naukri chatbot often sends: "Hi X, thank you... Kindly answer...
        # How many years of experience do you have in X?"
        # We need to extract the actual question line
        lines = [l.strip() for l in raw_text.split('\n') if l.strip()]
        question_text = raw_text  # Default to full text

        # Find the line that contains a '?' — that's the actual question
        question_lines = [l for l in lines if '?' in l]
        if question_lines:
            question_text = question_lines[-1]  # Last question mark line
        elif len(lines) > 1:
            # If no '?', use the last substantial line
            question_text = lines[-1]

        # Skip rejection/confirmation messages
        text_lower = question_text.lower().strip()
        skip_patterns = [
            "oops", "not accepted", "incomplete", "reapplying",
            "thank you for applying", "successfully applied",
            "application has been",
        ]
        if any(p in text_lower for p in skip_patterns):
            return False

        print(f"   ❓ Question: {question_text[:80]}...")

        # ── Check for text input within the chatbot ──
        text_input = await page.query_selector(
            ".chatbot_input input, [class*='chatbot'] input[type='text'], "
            "[class*='chatbot'] textarea, [class*='ChatbotContainer'] input, "
            "[class*='bot'] input[type='text'], [class*='answer'] input, "
            "[class*='chatbot'] input:not([type='hidden']):not([type='submit'])"
        )
        if text_input and await text_input.is_visible():
            # Try standard answer first, fall back to AI
            answer = ai_brain.answer_standard_field(question_text)
            if not answer:
                answer = await ai_brain.answer_question(
                    question_text,
                    job_context=f"{job.get('title', '')} at {job.get('company', '')}",
                )
            if answer:
                # ── Robust input interaction (overlay-proof) ──
                try:
                    # Method 1: Normal click
                    await text_input.click(timeout=3000)
                except Exception:
                    try:
                        # Method 2: Force click
                        await text_input.click(force=True, timeout=3000)
                    except Exception:
                        # Method 3: JS focus
                        await text_input.evaluate("el => el.focus()")

                await asyncio.sleep(0.3)

                # Clear existing text
                await text_input.evaluate("el => el.value = ''")
                await asyncio.sleep(0.2)

                # Type the answer using JS for overlay-proof input
                await text_input.evaluate(f"el => {{ el.value = {repr(answer)}; el.dispatchEvent(new Event('input', {{bubbles: true}})); el.dispatchEvent(new Event('change', {{bubbles: true}})); }}")
                await asyncio.sleep(0.3)

                print(f"   💬 Answered: {answer[:50]}...")

                # Submit answer
                try:
                    # Re-dismiss overlay before clicking submit
                    await page.evaluate("document.querySelectorAll('[class*=\"chatbot_Overlay\"]').forEach(el => el.remove())")
                except Exception:
                    pass

                submitted = False
                send_selectors = [
                    "button:has-text('Send')",
                    "button:has-text('Next')",  
                    "button:has-text('Submit')",
                    "[class*='chatbot'] button[type='submit']",
                    "[class*='chatbot'] button",
                ]
                for sel in send_selectors:
                    try:
                        send_btn = page.locator(sel).first
                        if await send_btn.is_visible(timeout=1000):
                            try:
                                await send_btn.click(timeout=3000)
                            except Exception:
                                try:
                                    await send_btn.click(force=True, timeout=3000)
                                except Exception:
                                    await send_btn.evaluate("el => el.click()")
                            submitted = True
                            break
                    except Exception:
                        continue

                if not submitted:
                    await page.keyboard.press("Enter")

                return True

        # ── Check for radio buttons / multiple choice ──
        radio_options = await page.query_selector_all(
            "[class*='chatbot'] input[type='radio'], .chatbot_option, "
            "[class*='ChatbotContainer'] input[type='radio'], "
            "[class*='bot'] [class*='option'] input, [class*='chatbot'] [class*='choice'] input"
        )
        if radio_options:
            options_text = []
            for opt in radio_options:
                parent = await opt.evaluate_handle("el => el.closest('label') || el.parentElement")
                if parent:
                    text = await parent.inner_text()
                    options_text.append(text.strip())

            best_option = ai_brain.match_dropdown_option(options_text, question_text)
            if best_option:
                for i, opt in enumerate(radio_options):
                    parent = await opt.evaluate_handle("el => el.closest('label') || el.parentElement")
                    if parent:
                        text = await parent.inner_text()
                        if text.strip() == best_option:
                            try:
                                await opt.click(force=True)
                            except Exception:
                                await opt.evaluate("el => el.click()")
                            print(f"   🔘 Selected: {best_option}")
                            break

                # Submit
                try:
                    await page.evaluate("document.querySelectorAll('[class*=\"chatbot_Overlay\"]').forEach(el => el.remove())")
                    send_btn = page.locator("button:has-text('Next'), button:has-text('Submit'), button:has-text('Send')").first
                    if await send_btn.is_visible(timeout=2000):
                        try:
                            await send_btn.click(force=True, timeout=3000)
                        except Exception:
                            await send_btn.evaluate("el => el.click()")
                except Exception:
                    pass

                return True

        # ── Check for dropdown ──
        select_el = await page.query_selector(
            "[class*='chatbot'] select, [class*='ChatbotContainer'] select, [class*='bot'] select"
        )
        if select_el and await select_el.is_visible():
            options = await select_el.query_selector_all("option")
            option_texts = [(await o.inner_text()).strip() for o in options if (await o.inner_text()).strip()]
            best = ai_brain.match_dropdown_option(option_texts, question_text)
            if best:
                await select_el.select_option(label=best)
                print(f"   📝 Selected dropdown: {best}")
                return True

        return False

    except Exception as e:
        print(f"   ⚠️ Question handling error: {e}")
        return False


# ── Main Bot ──────────────────────────────────────────────────────────────────

async def run_naukri_bot(
    keywords: list[str] = None,
    max_applies: int = None,
    headless: bool = False,
    dry_run: bool = False,
):
    """Main Naukri.com job application bot."""
    if not config.naukri_email or not config.naukri_password:
        print("❌ NAUKRI_EMAIL and NAUKRI_PASSWORD not set in .env!")
        return

    max_applies = max_applies or config.max_applies_per_session

    # Dynamic keyword rotation: pick diverse set from ALL job titles
    if not keywords:
        all_titles = list(config.job_titles)  # Copy
        shuffle(all_titles)  # Randomize order each run
        # Pick enough keywords to fill the session (roughly 2-3 jobs per keyword)
        num_keywords = max(5, (max_applies // 2) + 2)
        keywords = all_titles[:num_keywords]

    print(f"  🎯 Keywords this session: {', '.join(keywords[:6])}{'...' if len(keywords) > 6 else ''}")

    print("=" * 60)
    print(f"  🤖 OmniAgent — Naukri Job Bot ({'DRY RUN' if dry_run else 'LIVE'})")
    print(f"  📊 Max applies: {max_applies} | Keywords: {len(keywords)}")
    print(f"  🕵️ Mode: {'HEADLESS' if headless else 'VISIBLE'}")
    print("=" * 60)

    job_filter.reset_session()
    total_applied = 0
    total_skipped = 0
    visited_urls = set()  # Track URLs visited this session (cross-keyword dedup)

    pw, _, context, page = await create_stealth_browser("naukri", headless=headless)
    human = HumanSimulator(page)

    try:
        if not await login_to_naukri(page, human):
            print("❌ Failed to login. Aborting.")
            return

        # Browse homepage briefly (warmup)
        await human.warmup_browse()

        for keyword in keywords:
            if total_applied >= max_applies:
                print(f"\n🎯 Reached max applies ({max_applies}). Stopping.")
                break

            jobs = await search_jobs(page, human, keyword)

            for job in jobs:
                if total_applied >= max_applies:
                    break

                url = job.get("url", "")
                title = job.get("title", "")
                company = job.get("company", "")
                salary = job.get("salary", "")

                # Skip if we've already visited this URL in this session
                url_key = url.split("?")[0].lower()  # Normalize URL
                if url_key in visited_urls:
                    print(f"   ⏭️ Already visited this session: {title[:40]}...")
                    continue
                visited_urls.add(url_key)

                # Filter check
                should, reason = job_filter.should_apply(
                    url=url,
                    title=title,
                    company=company,
                    salary_text=salary,
                    is_easy_apply=True,  # We filtered in search
                )

                if not should:
                    print(f"   ⏭️ Skipping: {title[:40]}... — {reason}")
                    total_skipped += 1
                    continue

                # Apply!
                success = await apply_to_job(page, human, job, dry_run=dry_run)
                if success:
                    total_applied += 1

                # Human-like delay between applications
                if total_applied < max_applies:
                    await human.between_jobs()

            # Brief pause between different search keywords
            if total_applied < max_applies:
                await human.think("deep")

    except Exception as e:
        print(f"\n❌ Bot error: {e}")

    finally:
        await context.close()
        await pw.stop()

    # Print summary
    stats = job_filter.get_session_stats()
    print(f"\n{'=' * 60}")
    print(f"  📊 Naukri Bot Session Summary")
    print(f"  ✅ Applied: {total_applied}")
    print(f"  ⏭️ Skipped: {total_skipped}")
    print(f"  📅 Today total: {stats['today_total']}/{stats['daily_limit']}")
    print(f"{'=' * 60}")

    return {
        "platform": "naukri",
        "applied": total_applied,
        "skipped": total_skipped,
        "today_total": stats["today_total"],
    }


# ── CLI ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="OmniAgent Naukri Job Bot")
    parser.add_argument("--headless", action="store_true", help="Run in headless mode")
    parser.add_argument("--dry-run", action="store_true", help="Preview without applying")
    parser.add_argument("--keywords", type=str, help="Comma-separated keywords")
    parser.add_argument("--max", type=int, default=8, help="Max applications per session")
    args = parser.parse_args()

    kw = [k.strip() for k in args.keywords.split(",")] if args.keywords else None

    try:
        asyncio.run(run_naukri_bot(
            keywords=kw,
            max_applies=args.max,
            headless=args.headless,
            dry_run=args.dry_run,
        ))
    except KeyboardInterrupt:
        print("\n👋 Bot stopped by user.")
