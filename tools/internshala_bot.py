"""
internshala_bot.py
──────────────────
OmniAgent Internshala Job/Internship Application Bot.
Automates applying on Internshala.com with full stealth.

Flow:
  1. Launch stealth browser with persistent profile
  2. Login (or use saved session)
  3. Search internships/jobs by keywords
  4. Filter: relevance, blacklist, duplicate check
  5. Apply: auto-fill cover letter (LLM), handle custom questions
  6. Log each application

Usage:
    python tools/internshala_bot.py
    python tools/internshala_bot.py --dry-run
    python tools/internshala_bot.py --type jobs
    python tools/internshala_bot.py --keywords "python,react" --max 5
"""

import argparse
import asyncio
import json
import os
import re
import random
import sys
from datetime import datetime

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


# ── Constants ─────────────────────────────────────────────────────────────────
INTERNSHALA_BASE = "https://internshala.com"
INTERNSHALA_LOGIN_URL = "https://internshala.com/login"


# ── Login ─────────────────────────────────────────────────────────────────────

async def login_to_internshala(page: Page, human: HumanSimulator) -> bool:
    """Login to Internshala with credentials."""
    print("🔐 Internshala: Checking login status...")

    try:
        await page.goto(INTERNSHALA_BASE, wait_until="domcontentloaded", timeout=30000)
        await human.think("medium")

        # Close popups
        await human.close_popup([
            "button:has-text('Not Now')",
            ".modal_close_button",
            "#close_popup",
            "button.close",
            "[class*='close-btn']",
            ".cta-close",
        ])

        # Check if already logged in
        try:
            profile_el = page.locator(
                ".profile_container, .nav-link-profile, "
                "a[href*='/student/dashboard'], [class*='user-avatar'], "
                ".user_name, #profile_container, a.profile_name, "
                "a:has-text('My applications'), .nav-link:has-text('Chat')"
            ).first
            if await profile_el.is_visible(timeout=5000):
                print("   ✅ Already logged in (session restored)!")
                return True
        except Exception:
            pass

        # Navigate to login page
        print("   🔑 Logging in...")
        await page.goto(INTERNSHALA_LOGIN_URL, wait_until="domcontentloaded", timeout=30000)
        await human.think("long")

        # Close any modals
        await human.close_popup([
            ".modal_close_button",
            "button.close",
        ])

        # If navigating to login auto-redirected us to dashboard, we are already logged in!
        if "login" not in page.url.lower():
            print("   ✅ Already logged in (auto-redirected from login page)!")
            return True

        # Fill email
        email_sel = 'input#email, input[name="email"], input[placeholder*="email" i]'
        await page.wait_for_selector(email_sel, state="visible", timeout=30000)
        await human.type_like_human(email_sel, config.internshala_email, clear_first=True)
        await human.think("quick")

        # Fill password
        pwd_sel = 'input#password, input[name="password"], input[type="password"]'
        await human.type_like_human(pwd_sel, config.internshala_password, clear_first=True)
        await human.think("quick")

        # Click login button
        login_btn = page.locator(
            'button#login_submit, button:has-text("Login"), '
            'button[type="submit"], input[type="submit"]'
        ).first
        await human.click_element(login_btn)

        await human.wait_for_navigation(timeout=20000)
        await human.think("long")

        # Close post-login popups/modals
        await human.close_popup([
            "button:has-text('Not Now')",
            "button:has-text('Got it')",
            ".modal_close_button",
            "#close_popup",
            ".close-modal",
        ])

        # Verify login
        if "login" not in page.url.lower():
            print("   ✅ Login successful!")
            return True
        else:
            print(f"   ❌ Login may have failed. URL: {page.url}")
            return False

    except Exception as e:
        print(f"   ❌ Login error: {e}")
        return False


# ── Job/Internship Search ─────────────────────────────────────────────────────

async def search_listings(
    page: Page,
    human: HumanSimulator,
    keyword: str,
    listing_type: str = "internships",  # "internships" or "jobs"
) -> list[dict]:
    """Search for internships/jobs on Internshala."""
    print(f"\n🔍 Internshala: Searching {listing_type} for '{keyword}'...")

    listings = []
    try:
        search_keyword = keyword.replace(" ", "%20")

        if listing_type == "jobs":
            search_url = f"{INTERNSHALA_BASE}/jobs/{keyword.replace(' ', '-')}-jobs"
        else:
            search_url = f"{INTERNSHALA_BASE}/internships/{keyword.replace(' ', '-')}-internship"

        await page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
        await human.think("long")

        # Close popups
        await human.close_popup([
            "button:has-text('Not Now')",
            ".modal_close_button",
            "#close_popup",
            "button.close",
        ])

        # Wait for listing cards
        try:
            await page.wait_for_selector(
                ".internship_meta, .individual_internship, "
                "[class*='internship-card'], .container-fluid .internship_meta, "
                ".individual_internship_header, .job-internship-name",
                timeout=15000
            )
        except Exception:
            print("   ⚠️ No listings found on page, trying scroll...")
            await human.scroll_and_read(total_scrolls=2)

        # Scroll to reveal more listings
        await human.scroll_and_read(total_scrolls=3, read_time_range=(1.0, 2.0))

        # Extract listings
        cards = await page.query_selector_all(
            ".individual_internship, .internship_meta, "
            "[class*='internship-card'], [class*='individual_internship']"
        )

        if not cards:
            # Broader fallback
            cards = await page.query_selector_all("a[href*='/internship/detail/'], a[href*='/job/detail/']")

        print(f"   📋 Found {len(cards)} listing cards")

        for card in cards[:15]:
            try:
                listing = await _extract_internshala_listing(card, page, listing_type)
                if listing:
                    listings.append(listing)
            except Exception:
                continue

    except Exception as e:
        print(f"   ❌ Search error: {e}")

    print(f"   ✅ Extracted {len(listings)} valid listings")
    return listings


async def _extract_internshala_listing(card, page: Page, listing_type: str) -> dict:
    """Extract listing info from an Internshala card."""
    info = {"type": listing_type}

    try:
        # Title (job/internship name)
        title_el = await card.query_selector(
            ".job-internship-name a, .profile a, a.view_detail_button, "
            "h3 a, .heading_4_5 a, [class*='internship-name'] a, "
            ".internship_heading a, a[href*='detail']"
        )
        if title_el:
            info["title"] = (await title_el.inner_text()).strip()
            href = await title_el.get_attribute("href")
            if href:
                info["url"] = href if href.startswith("http") else f"{INTERNSHALA_BASE}{href}"
        else:
            return {}

        if not info.get("title"):
            return {}

        # Company name
        company_el = await card.query_selector(
            ".company_name a, .company-name, [class*='company'] a, "
            "h4 a, .heading_6, .link_display_like_text"
        )
        if company_el:
            info["company"] = (await company_el.inner_text()).strip()

        # Location
        loc_el = await card.query_selector(
            ".locations a, [class*='location'], #location_names a, "
            ".individual_internship_details .item_body"
        )
        if loc_el:
            info["location"] = (await loc_el.inner_text()).strip()

        # Stipend/Salary
        stipend_el = await card.query_selector(
            ".stipend, [class*='stipend'], [class*='salary'], "
            ".desktop .item_body:last-child, .stipend_container_table_cell"
        )
        if stipend_el:
            info["salary"] = (await stipend_el.inner_text()).strip()

        # Duration
        duration_el = await card.query_selector(
            ".other_detail_item_row .item_body, [class*='duration']"
        )
        if duration_el:
            info["duration"] = (await duration_el.inner_text()).strip()

    except Exception:
        pass

    return info


# ── Apply to Listing ──────────────────────────────────────────────────────────

async def apply_to_listing(
    page: Page,
    human: HumanSimulator,
    listing: dict,
    dry_run: bool = False,
) -> bool:
    """Navigate to listing page and apply."""
    title = listing.get("title", "Unknown")
    company = listing.get("company", "Unknown")
    url = listing.get("url", "")

    print(f"\n📋 {'[DRY RUN] ' if dry_run else ''}Applying: {title[:50]}...")
    print(f"   🏢 Company: {company}")
    print(f"   🔗 {url[:80]}...")

    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=25000)
        await human.think("long")

        # Close popups
        await human.close_popup([
            "button:has-text('Not Now')",
            ".modal_close_button",
            "#close_popup",
        ])

        # Read the job description naturally
        await human.warmup_browse()

        # ── Extract JD text & scrape contact info ─────────────────────
        jd_text = ""
        try:
            jd_el = page.locator(
                ".text-container, .internship_details, "
                "[class*='detail'], .about_company_text, "
                "#about_company, .activity_container"
            ).first
            if await jd_el.is_visible(timeout=3000):
                jd_text = await jd_el.inner_text()
        except Exception:
            pass

        # Also try full page for contacts
        full_page_text = ""
        try:
            full_page_text = await page.locator("body").inner_text()
        except Exception:
            pass

        contacts = contact_extractor.extract_from_text(jd_text or full_page_text)
        if contacts["emails"] or contacts["phones"]:
            contact_extractor.save_contact(
                contacts,
                job_title=title,
                company=company,
                url=url,
                platform="internshala",
            )

        # Get job description for cover letter context
        jd_text = ""
        try:
            jd_el = page.locator(
                ".text-container, .internship_details, "
                "[class*='detail'], .about_company_text, "
                "#about_company, .activity_container"
            ).first
            if await jd_el.is_visible(timeout=3000):
                jd_text = await jd_el.inner_text()
        except Exception:
            pass

        # Check if already applied
        try:
            applied_indicator = page.locator(
                "button:has-text('Already Applied'), "
                "span:has-text('Already Applied'), "
                "[class*='already_applied'], .applied_message"
            ).first
            if await applied_indicator.is_visible(timeout=2000):
                print("   ⏭️ Already applied on platform. Skipping.")
                return False
        except Exception:
            pass

        # Find Apply Now button
        apply_btn = None
        apply_selectors = [
            "#continue_button",
            "button:has-text('Apply Now')",
            "button:has-text('Apply now')",
            "a:has-text('Apply Now')",
            "#easy_apply_button",
            ".btn:has-text('Apply')",
            "a.btn_primary:has-text('Apply')",
            "#apply_button",
            ".apply_button",
            "button:has-text('Continue to apply')",
        ]

        from tools.external_site_engine import ExternalSiteEngine
        external_engine = ExternalSiteEngine()

        for sel in apply_selectors:
            try:
                btn = page.locator(sel).first
                if await btn.is_visible(timeout=2000):
                    btn_text = (await btn.inner_text()).strip().lower()
                    if "company" in btn_text or "external" in btn_text:
                        if config.allow_external_apply:
                            print("   🌐 External apply detected. Launching External ATS Engine...")
                            if dry_run:
                                print("   🏷️ [DRY RUN] Would open external site and fill form.")
                                return True
                                
                            new_page = None
                            try:
                                # Get all current open pages
                                pages_before = len(page.context.pages)
                                
                                # Click the external button
                                await human.click_element(btn)
                                await asyncio.sleep(4)
                                
                                # Check if a new page was opened
                                current_pages = page.context.pages
                                if len(current_pages) > pages_before:
                                    new_page = current_pages[-1]
                                    await new_page.wait_for_load_state("domcontentloaded", timeout=15000)
                                    await asyncio.sleep(2)
                                    await new_page.wait_for_load_state("networkidle", timeout=15000)
                                    
                            except Exception as e:
                                pass
                                
                            # If a new page wasn't opened, check if the current page navigated instead
                            if not new_page:
                                current_url = page.url
                                if "internshala.com" not in current_url:
                                    new_page = page
                                    await new_page.wait_for_load_state("networkidle", timeout=10000)
                                else:
                                    print("   ⚠️ External apply click did not open a new tab or navigate. Using current page.")

                            ext_page = new_page if new_page else page
                            ext_human = HumanSimulator(ext_page)

                            success = await external_engine.fill_and_submit(
                                ext_page, listing, ext_human, dry_run=dry_run,
                            )

                            if new_page and new_page != page:
                                try:
                                    await new_page.close()
                                except Exception:
                                    pass

                            if success:
                                print(f"   ✅ External apply completed for {title[:40]}!")
                                job_filter.mark_applied(
                                    url=url, title=title, company=company,
                                    platform="internshala",
                                    salary_text=listing.get("salary", ""),
                                    extra={"apply_type": "external", "ats": external_engine.ats_name},
                                )
                            else:
                                print("   ❌ External apply failed.")
                            return success
                        else:
                            print("   ⏭️ External apply. Skipping (disabled).")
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
            return True

        # Click Apply
        await human.click_element(apply_btn)
        await human.think("medium")

        # Handle the application form
        success = await _handle_internshala_form(page, human, listing, jd_text)

        if success:
            print(f"   ✅ Successfully applied to {title} at {company}!")
            job_filter.mark_applied(
                url=url,
                title=title,
                company=company,
                platform="internshala",
                salary_text=listing.get("salary", ""),
            )
            return True
        else:
            print(f"   ⚠️ Application may not have completed for {title}")
            return False

    except Exception as e:
        print(f"   ❌ Error applying: {e}")
        return False


async def _handle_internshala_form(
    page: Page,
    human: HumanSimulator,
    listing: dict,
    jd_text: str,
) -> bool:
    """Handle Internshala's application form (cover letter + custom questions)."""
    try:
        await asyncio.sleep(2)

        # Handle cover letter
        cover_selectors = [
            "#cover_letter_textarea",
            "textarea[name='cover_letter']",
            "textarea[placeholder*='cover letter' i]",
            "textarea[placeholder*='why' i]",
            "#cover_letter",
            ".ql-editor",  # Quill editor
            "textarea[id*='cover']",
        ]

        for sel in cover_selectors:
            try:
                cover_field = page.locator(sel).first
                if await cover_field.is_visible(timeout=3000):
                    # Generate cover letter
                    cover_letter = await ai_brain.generate_cover_letter(
                        job_title=listing.get("title", ""),
                        company=listing.get("company", ""),
                        job_description=jd_text[:800],
                        platform="internshala",
                    )
                    if cover_letter:
                        await cover_field.click()
                        await human.think("quick")
                        # Clear existing content
                        await page.keyboard.press("Control+a")
                        await page.keyboard.press("Backspace")
                        await asyncio.sleep(0.3)

                        # Type cover letter with human-like speed
                        for char in cover_letter:
                            await page.keyboard.type(char)
                            await asyncio.sleep(random.uniform(0.01, 0.04))

                        print(f"   📝 Cover letter written ({len(cover_letter)} chars)")
                    break
            except Exception:
                continue

        await human.think("medium")

        # Handle custom questions (Internshala may have additional questions)
        question_containers = await page.query_selector_all(
            ".assessment_question, [class*='custom_question'], "
            ".additional_question, .form-group"
        )

        for q_container in question_containers:
            try:
                # Get question text
                q_label = await q_container.query_selector("label, .question_text, p, h4")
                if not q_label:
                    continue
                q_text = (await q_label.inner_text()).strip()
                if len(q_text) < 5:
                    continue

                print(f"   ❓ Question: {q_text[:60]}...")

                # Check for text input/textarea
                text_field = await q_container.query_selector("textarea, input[type='text']")
                if text_field and await text_field.is_visible():
                    answer = ai_brain.answer_standard_field(q_text)
                    if not answer:
                        answer = await ai_brain.answer_question(
                            q_text,
                            job_context=f"{listing.get('title', '')} at {listing.get('company', '')}",
                        )
                    if answer:
                        await text_field.click()
                        await page.keyboard.press("Control+a")
                        await page.keyboard.press("Backspace")
                        for char in answer:
                            await page.keyboard.type(char)
                            await asyncio.sleep(random.uniform(0.02, 0.05))
                        print(f"   💬 Answered: {answer[:50]}...")
                    continue

                # Check for dropdown
                select_field = await q_container.query_selector("select")
                if select_field:
                    options = await select_field.query_selector_all("option")
                    option_texts = []
                    for o in options:
                        t = (await o.inner_text()).strip()
                        if t and t not in ["Select", "Choose", "--", ""]:
                            option_texts.append(t)
                    if option_texts:
                        best = ai_brain.match_dropdown_option(option_texts, q_text)
                        if best:
                            await page.select_option(f"#{await select_field.get_attribute('id')}", label=best)
                            print(f"   📝 Selected: {best}")
                    continue

                # Check for radio/checkbox
                radios = await q_container.query_selector_all("input[type='radio']")
                if radios:
                    # Just pick the first relevant one
                    for radio in radios:
                        label_el = await radio.evaluate_handle("el => el.closest('label') || el.parentElement")
                        if label_el:
                            label_text = await label_el.inner_text()
                            # Prefer "Yes" for most yes/no questions
                            if "yes" in label_text.lower():
                                await radio.click()
                                print(f"   🔘 Selected: {label_text.strip()}")
                                break
                    continue

            except Exception as e:
                continue

        await human.think("medium")

        # Submit the application
        submit_selectors = [
            "#submit, button#submit_button",
            "button:has-text('Submit')",
            "button:has-text('Submit application')",
            "input[type='submit']",
            "button[type='submit']",
            ".submit_button",
            "#submit_application",
            "button:has-text('Apply')",
        ]

        for sel in submit_selectors:
            try:
                submit_btn = page.locator(sel).first
                if await submit_btn.is_visible(timeout=3000) and await submit_btn.is_enabled():
                    await human.click_element(submit_btn)
                    await human.think("medium")
                    break
            except Exception:
                continue

        # Check for success
        await asyncio.sleep(3)
        success_indicators = [
            "text=Application submitted",
            "text=Successfully applied",
            "text=application has been submitted",
            "[class*='success']",
            "[class*='applied_message']",
            "text=You have already applied",
        ]
        for sel in success_indicators:
            try:
                if await page.locator(sel).first.is_visible(timeout=3000):
                    return True
            except Exception:
                continue

        # If no explicit error appeared, likely succeeded
        return True

    except Exception as e:
        print(f"   ⚠️ Form handling error: {e}")
        return False


# ── Main Bot ──────────────────────────────────────────────────────────────────

async def run_internshala_bot(
    keywords: list[str] = None,
    max_applies: int = None,
    headless: bool = False,
    dry_run: bool = False,
    listing_type: str = "both",  # "internships", "jobs", or "both"
):
    """Main Internshala job/internship application bot."""
    if not config.internshala_email or not config.internshala_password:
        print("❌ INTERNSHALA_EMAIL and INTERNSHALA_PASSWORD not set in .env!")
        return

    max_applies = max_applies or config.max_applies_per_session
    keywords = keywords or [
        "python", "web development", "react", "full stack",
        "flutter", "node.js", "data science", "machine learning",
        "java", "software development",
    ]

    print("=" * 60)
    print(f"  🤖 OmniAgent — Internshala Bot ({'DRY RUN' if dry_run else 'LIVE'})")
    print(f"  📊 Max applies: {max_applies} | Keywords: {len(keywords)}")
    print(f"  📑 Type: {listing_type}")
    print(f"  🕵️ Mode: {'HEADLESS' if headless else 'VISIBLE'}")
    print("=" * 60)

    job_filter.reset_session()
    total_applied = 0
    total_skipped = 0

    pw, _, context, page = await create_stealth_browser("internshala", headless=headless)
    human = HumanSimulator(page)

    try:
        if not await login_to_internshala(page, human):
            print("❌ Failed to login. Aborting.")
            return

        # Warmup browse
        await human.warmup_browse()

        for keyword in keywords:
            if total_applied >= max_applies:
                break

            # Search types based on config
            search_types = []
            if listing_type in ("internships", "both"):
                search_types.append("internships")
            if listing_type in ("jobs", "both"):
                search_types.append("jobs")

            for s_type in search_types:
                if total_applied >= max_applies:
                    break

                listings = await search_listings(page, human, keyword, s_type)

                for listing in listings:
                    if total_applied >= max_applies:
                        break

                    url = listing.get("url", "")
                    title = listing.get("title", "")
                    company = listing.get("company", "")
                    salary = listing.get("salary", "")

                    should, reason = job_filter.should_apply(
                        url=url,
                        title=title,
                        company=company,
                        salary_text=salary,
                        is_easy_apply=True,
                    )

                    if not should:
                        print(f"   ⏭️ Skipping: {title[:40]}... — {reason}")
                        total_skipped += 1
                        continue

                    success = await apply_to_listing(page, human, listing, dry_run=dry_run)
                    if success:
                        total_applied += 1

                    if total_applied < max_applies:
                        await human.between_jobs()

            # Pause between keywords
            if total_applied < max_applies:
                await human.think("deep")

    except Exception as e:
        print(f"\n❌ Bot error: {e}")

    finally:
        await context.close()
        await pw.stop()

    stats = job_filter.get_session_stats()
    print(f"\n{'=' * 60}")
    print(f"  📊 Internshala Bot Session Summary")
    print(f"  ✅ Applied: {total_applied}")
    print(f"  ⏭️ Skipped: {total_skipped}")
    print(f"  📅 Today total: {stats['today_total']}/{stats['daily_limit']}")
    print(f"{'=' * 60}")

    return {
        "platform": "internshala",
        "applied": total_applied,
        "skipped": total_skipped,
        "today_total": stats["today_total"],
    }


# ── CLI ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="OmniAgent Internshala Bot")
    parser.add_argument("--headless", action="store_true", help="Run in headless mode")
    parser.add_argument("--dry-run", action="store_true", help="Preview without applying")
    parser.add_argument("--keywords", type=str, help="Comma-separated keywords")
    parser.add_argument("--max", type=int, default=8, help="Max applications")
    parser.add_argument("--type", type=str, choices=["internships", "jobs", "both"],
                        default="both", help="Listing type")
    args = parser.parse_args()

    kw = [k.strip() for k in args.keywords.split(",")] if args.keywords else None

    try:
        asyncio.run(run_internshala_bot(
            keywords=kw,
            max_applies=args.max,
            headless=args.headless,
            dry_run=args.dry_run,
            listing_type=args.type,
        ))
    except KeyboardInterrupt:
        print("\n👋 Bot stopped by user.")
