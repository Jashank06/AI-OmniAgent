"""
universal_apply_engine.py
─────────────────────────
OmniAgent Universal Job Application Engine.
One engine to rule all job portals — reads platform configs from platform_registry.py
and performs login → search → apply on ANY supported platform.

Features:
  • Config-driven: No platform-specific code needed
  • AI Fallback: If selectors fail, uses DOM analysis + LLM to find elements
  • Smart deduplication: Cross-keyword URL tracking
  • Contact extraction: Scrapes recruiter emails/phones from JDs
  • Human simulation: All interactions use stealth browser + human simulator

Usage:
    from tools.universal_apply_engine import UniversalApplyEngine
    engine = UniversalApplyEngine("timesjobs")
    await engine.run(max_applies=5, dry_run=True)
"""

import asyncio
import os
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

from playwright.async_api import Page

from tools.job_bot_config import config
from tools.platform_registry import get_platform, TYPE_FREELANCE, TYPE_PROFILE_ONLY
from tools.stealth_browser import create_stealth_browser
from tools.human_simulator import HumanSimulator
from tools.job_ai_brain import ai_brain
from tools.job_filter_engine import job_filter
from tools.contact_extractor import contact_extractor
from tools.external_site_engine import external_engine


class UniversalApplyEngine:
    """Config-driven job application engine for any platform."""

    def __init__(self, platform_name: str):
        self.platform_name = platform_name.lower()
        self.platform = get_platform(platform_name)
        if not self.platform:
            raise ValueError(f"Unknown platform: {platform_name}")
        self.name = self.platform["name"]
        self.page = None
        self.human = None
        self.visited_urls = set()

    # ── Login ─────────────────────────────────────────────────────────────

    async def login(self) -> bool:
        """Login to the platform using config-defined selectors."""
        login_cfg = self.platform["login"]
        print(f"🔐 {self.name}: Checking login status...")

        try:
            # Navigate to base URL first, check if already logged in
            await self.page.goto(
                self.platform["base_url"],
                wait_until="domcontentloaded",
                timeout=30000
            )
            await self.human.think("medium")

            # Close any popups
            await self.human.close_popup(login_cfg.get("popup_close", []))

            # Check if already logged in
            success_sel = login_cfg.get("success_indicator", "")
            guest_sel = login_cfg.get("guest_indicator", "")
            if success_sel:
                try:
                    # If guest indicators (like Sign In button) are visible, we are NOT logged in
                    if guest_sel:
                        guest_el = self.page.locator(guest_sel).first
                        if await guest_el.count() > 0 and await guest_el.is_visible(timeout=2000):
                            print(f"   👤 Guest session detected via indicator. Need to login.")
                        else:
                            indicator = self.page.locator(success_sel).first
                            if await indicator.is_visible(timeout=10000):
                                print(f"   ✅ Already logged in to {self.name}!")
                                return True
                    else:
                        indicator = self.page.locator(success_sel).first
                        if await indicator.is_visible(timeout=10000):
                            print(f"   ✅ Already logged in to {self.name}!")
                            return True
                except Exception:
                    pass


            # Get credentials from .env
            email = os.environ.get(self.platform.get("env_email", ""), "")
            password = os.environ.get(self.platform.get("env_password", ""), "")

            if not email or not password:
                print(f"   ⚠️ No credentials for {self.name}. Set {self.platform.get('env_email', '?')} in .env")
                return False

            print(f"   🔑 Logging in with credentials...")

            # Navigate to login page
            await self.page.goto(
                login_cfg["url"],
                wait_until="domcontentloaded",
                timeout=30000
            )
            
            # 🛡️ Cloudflare / Turnstile / Security Detection Polling
            print("   🔍 Detecting login form or security challenge...", flush=True)
            found_login = False
            for attempt in range(30): # 30s polling for slow VPS
                title = await self.page.title()
                
                # Check for login field (pick visible one)
                email_sel = login_cfg.get("email_selector", "input[name='email']")
                email_loc = self.page.locator(email_sel)
                email_count = await email_loc.count()
                
                email_el = None
                for i in range(email_count):
                    el = email_loc.nth(i)
                    if await el.is_visible():
                        email_el = el
                        found_login = True
                        break
                
                if found_login:
                    break

                await asyncio.sleep(1) # Wait 1s between polls
                
                if email_count > 0:
                    print(f"   ⚠️ Login field exists ({email_count} found) but none are visible. Checking for triggers...")
                
                # Check for trigger (e.g. "Jobseeker Login" button)
                trigger_sel = login_cfg.get("trigger_selector")
                if trigger_sel:
                    try:
                        trigger_btn = self.page.locator(trigger_sel).first
                        if await trigger_btn.count() > 0:
                            print(f"   🖱️ Clicking login trigger: {trigger_sel}", flush=True)
                            await trigger_btn.click(force=True)
                            await asyncio.sleep(2)
                            if await self.page.locator(email_sel).first.is_visible(timeout=2000):
                                found_login = True
                                break
                            else:
                                print(f"   ⚠️ Trigger didn't reveal form. Attempting direct navigation to {login_cfg['url']}")
                                await self.page.goto(login_cfg["url"], wait_until="domcontentloaded")
                                await asyncio.sleep(3)
                    except Exception as e:
                        print(f"   ⚠️ Trigger click failed: {str(e)}")
                
                # Check for challenge
                page_content = await self.page.content()
                content_lower = page_content.lower()
                chal_detected = (
                    "just a moment" in title.lower() or 
                    "security verification" in title.lower() or 
                    "cloudflare" in content_lower or
                    "datadome" in content_lower or
                    "captcha" in content_lower
                )
                if chal_detected or await self.page.locator("iframe[src*='challenges.cloudflare.com'], iframe[src*='captcha-delivery.com']").count() > 0:
                    print(f"   🛡️ Security challenge detected! Waiting for resolution...", flush=True)
                    try:
                        await self.page.wait_for_selector(email_sel, timeout=60000)
                        print("   ✅ Challenge resolved/bypassed!", flush=True)
                        found_login = True
                        break
                    except Exception:
                        print("   ⚠️ Challenge timeout. Attempting to proceed anyway...", flush=True)
                
                await asyncio.sleep(1)
            
            if not found_login:
                print("   ⚠️ Login form not found after 15s. Checking for popups...", flush=True)

            await self.human.think("long")
            await self.human.close_popup(login_cfg.get("popup_close", []))

            # If navigating to login auto-redirected us away, we are likely already logged in!
            if login_cfg["url"] not in self.page.url and "login" not in self.page.url.lower():
                # Verify we actually see a success indicator, otherwise we were just kicked to the homepage
                if success_sel:
                    try:
                        indicator = self.page.locator(success_sel).first
                        if await indicator.is_visible(timeout=5000):
                            print(f"   ✅ Already logged in to {self.name} (auto-redirected)!")
                            return True
                        else:
                            print(f"   ⚠️ Auto-redirected away from login, but no success indicator found. Login failed.")
                    except Exception:
                        pass
                else:
                    print(f"   ✅ Already logged in to {self.name} (auto-redirected, no indicator to check)!")
                    return True

            # Transition to appropriate login flow (standard or two-step)
            if login_cfg.get("two_step"):
                await self._two_step_login(login_cfg, email, password)
            else:
                await self._standard_login(login_cfg, email, password)

            # Wait for navigation or success indicator (sequential — avoids execution-context race)
            print("   ⏳ Waiting for login completion...", flush=True)
            try:
                await self.page.wait_for_load_state("domcontentloaded", timeout=20000)
            except Exception:
                pass

            # Wait for navigation
            await self.human.wait_for_navigation(timeout=20000)
            await self.human.think("long")

            # Close post-login popups
            await self.human.close_popup(login_cfg.get("popup_close", []))

            # Verify login
            success_sel = login_cfg.get("success_indicator")
            if success_sel:
                try:
                    indicator = self.page.locator(success_sel).first
                    if await indicator.is_visible(timeout=8000):
                        print(f"   ✅ Login successful!", flush=True)
                        return True
                except Exception:
                    pass

            # Fallback: check URL
            current_url = self.page.url.lower()
            if "login" not in current_url:
                print(f"   ✅ Login successful! (URL check)", flush=True)
                return True

            print(f"   ❌ Login may have failed. URL: {self.page.url}", flush=True)
            return False

        except Exception as e:
            print(f"   ❌ Login error: {e}", flush=True)
            # Diagnostic Screenshot on failure
            try:
                os.makedirs("tmp/debug", exist_ok=True)
                timestamp = int(datetime.now().timestamp())
                path = f"tmp/debug/login_fail_{self.name}_{timestamp}.png"
                await self.page.screenshot(path=path)
                print(f"   📸 Screenshot saved: {path}", flush=True)
                
                html_path = f"tmp/debug/login_fail_{self.name}_{timestamp}.html"
                with open(html_path, "w") as f:
                    f.write(await self.page.content())
                print(f"   📄 HTML source saved: {html_path}", flush=True)
            except Exception as se:
                print(f"   ⚠️ Could not save diagnostics: {se}", flush=True)
            return False

    async def _standard_login(self, login_cfg: dict, email: str, password: str):
        """Standard email + password + submit flow."""
        # Fill email (pick visible)
        email_sel = login_cfg["email_selector"]
        email_loc = self.page.locator(email_sel)
        email_el = None
        for i in range(await email_loc.count()):
            if await email_loc.nth(i).is_visible():
                email_el = email_loc.nth(i)
                break
        if not email_el: email_el = email_loc.first
        
        await email_el.wait_for(state="visible", timeout=45000)
        # Use our robust click-and-type approach
        await self.human.click_element(email_el)
        await self.page.keyboard.press("Meta+a" if random.random() > 0.5 else "Control+a")
        await self.page.keyboard.press("Backspace")
        await self.human.type_like_human(email_sel, email, click_first=False) # Use selector for typing CADENCE
        await self.human.think("quick")

        # Fill password (pick visible)
        pwd_sel = login_cfg["password_selector"]
        pwd_loc = self.page.locator(pwd_sel)
        pwd_el = None
        for i in range(await pwd_loc.count()):
            if await pwd_loc.nth(i).is_visible():
                pwd_el = pwd_loc.nth(i)
                break
        if not pwd_el: pwd_el = pwd_loc.first
        
        await self.human.click_element(pwd_el)
        await self.page.keyboard.press("Meta+a" if random.random() > 0.5 else "Control+a")
        await self.page.keyboard.press("Backspace")
        await self.human.type_like_human(pwd_sel, password, click_first=False)
        await self.human.think("quick")

        # Click submit (pick visible)
        submit_sel = login_cfg["submit_selector"]
        submit_loc = self.page.locator(submit_sel)
        submit_btn = None
        for i in range(await submit_loc.count()):
            if await submit_loc.nth(i).is_visible():
                submit_btn = submit_loc.nth(i)
                break
        if not submit_btn: submit_btn = submit_loc.first
        await self.human.click_element(submit_btn)

    async def _two_step_login(self, login_cfg: dict, email: str, password: str):
        """Two-step login: email first, then password on next page."""
        # Step 1: Email (pick visible)
        email_sel = login_cfg["email_selector"]
        email_loc = self.page.locator(email_sel)
        email_el = None
        for i in range(await email_loc.count()):
            if await email_loc.nth(i).is_visible():
                email_el = email_loc.nth(i)
                break
        if not email_el: email_el = email_loc.first
        
        await email_el.wait_for(state="visible", timeout=30000) # Increased timeout
        await self.human.click_element(email_el)
        await self.page.keyboard.press("Meta+a" if random.random() > 0.5 else "Control+a")
        await self.page.keyboard.press("Backspace")
        await self.human.type_like_human(email_sel, email, click_first=False)
        await self.human.think("quick")

        # Click continue/next (pick visible)
        cont_sel = login_cfg.get("continue_selector", login_cfg["submit_selector"])
        cont_loc = self.page.locator(cont_sel)
        cont_btn = None
        for i in range(await cont_loc.count()):
            if await cont_loc.nth(i).is_visible():
                cont_btn = cont_loc.nth(i)
                break
        if not cont_btn: cont_btn = cont_loc.first
        await self.human.click_element(cont_btn)
        await self.human.think("long")

        # Step 2: Password (new page/section) (pick visible)
        pwd_sel = login_cfg["password_selector"]
        pwd_loc = self.page.locator(pwd_sel)
        pwd_el = None
        for i in range(await pwd_loc.count()):
            if await pwd_loc.nth(i).is_visible():
                pwd_el = pwd_loc.nth(i)
                break
        if not pwd_el: pwd_el = pwd_loc.first
        
        await pwd_el.wait_for(state="visible", timeout=45000)
        await self.human.click_element(pwd_el)
        await self.page.keyboard.press("Meta+a" if random.random() > 0.5 else "Control+a")
        await self.page.keyboard.press("Backspace")
        await self.human.type_like_human(pwd_sel, password, click_first=False)
        await self.human.think("quick")

        # Click final login (pick visible)
        submit_sel = login_cfg["submit_selector"]
        submit_loc = self.page.locator(submit_sel)
        submit_btn = None
        for i in range(await submit_loc.count()):
            if await submit_loc.nth(i).is_visible():
                submit_btn = submit_loc.nth(i)
                break
        if not submit_btn: submit_btn = submit_loc.first
        await self.human.click_element(submit_btn)

    # ── Search ────────────────────────────────────────────────────────────

    async def search_jobs(self, keyword: str) -> list[dict]:
        """Search for jobs using platform config."""
        search_cfg = self.platform.get("search", {})
        url_template = search_cfg.get("url_template", "")

        if not url_template:
            print(f"   ⚠️ No search URL configured for {self.name}")
            return []

        print(f"\n🔍 {self.name}: Searching for '{keyword}'...")

        jobs = []
        seen_hashes = set()
        try:
            # Build search URL
            keyword_slug = keyword.lower().replace(" ", "-")
            kw_len = len(keyword)
            search_url = url_template.format(
                keyword=keyword.replace(" ", "+"),
                keyword_slug=keyword_slug,
                kw_len=kw_len,
            )
            # Append filters and sort
            search_url += search_cfg.get("experience_filter", "")
            search_url += search_cfg.get("sort_by_date", "")

            await self.page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
            await self.human.think("long")

            # Close popups
            await self.human.close_popup(
                self.platform["login"].get("popup_close", [])
            )

            card_sel = search_cfg.get("job_card_selector", "")
            if card_sel:
                try:
                    await self.page.wait_for_selector(card_sel, timeout=15000)
                except Exception:
                    print(f"   ⚠️ No job cards found, trying to scroll...")
                    await self.human.scroll_and_read(total_scrolls=2)

            # Scroll to load more
            for _ in range(3):
                await self.human.scroll_and_read(total_scrolls=1, read_time_range=(0.5, 1.0))
                await self.human.close_popup(self.platform["login"].get("popup_close", []))


            # Extract job cards
            await self.human.close_popup(self.platform["login"].get("popup_close", []))
            cards = await self.page.query_selector_all(card_sel) if card_sel else []


            if not cards:
                # Fallback: try generic job links
                cards = await self.page.query_selector_all(
                    "a[href*='job'], a[href*='internship'], a[href*='opportunity']"
                )

            print(f"   📋 Found {len(cards)} job cards")

            new_this_page = 0
            for idx, card in enumerate(cards):
                try:
                    info = await self._extract_job_info(card, search_cfg)
                    print(f"   🐛 Extracted: {info.get('title')} | URL: {info.get('url')} | Modal: {bool(self.platform.get('apply', {}).get('modal_trigger_selector'))}")
                    info["_card_index"] = idx  # Save index for SPA modal applications
                    
                    # Check if it has a URL OR if the platform uses a modal
                    has_url = bool(info.get("url"))
                    has_modal = bool(self.platform.get("apply", {}).get("modal_trigger_selector"))
                    
                    if (has_url or has_modal) and info.get("title"):
                        # Generate a unique hash
                        url_or_idx = info.get("url") or f"modal_{idx}_{info.get('title')}"
                        job_hash = f"{info['title']}-{info.get('company', '')}-{url_or_idx}"
                        if job_hash not in seen_hashes:
                            seen_hashes.add(job_hash)
                            jobs.append(info)
                            new_this_page += 1
                        else:
                            print(f"   ⚠️ Job hash seen: {job_hash}")
                    else:
                        print(f"   ⚠️ Condition failed. URL: {has_url}, Modal: {has_modal}, Title: {info.get('title')}")
                except Exception as e:
                    print(f"   ❌ Exception in loop: {e}")
                    continue

        except Exception as e:
            print(f"   ❌ Search error: {e}")

        print(f"   ✅ Extracted {len(jobs)} valid job listings")
        return jobs

    async def _handle_bulk_apply(self, keyword: str, count_needed: int, dry_run: bool = False) -> int:
        """Handle bulk application on platforms that support it (like Hirist)."""
        bulk_cfg = self.platform.get("bulk_apply", {})
        if not bulk_cfg or not bulk_cfg.get("enabled"):
            return 0

        print(f"\n📦 {self.name}: Attempting bulk apply for '{keyword}'...")

        search_cfg = self.platform.get("search", {})
        url_template = search_cfg.get("url_template", "")
        keyword_slug = keyword.lower().replace(" ", "-")
        search_url = url_template.format(
            keyword=keyword.replace(" ", "+"),
            keyword_slug=keyword_slug,
            kw_len=len(keyword),
        )
        search_url += search_cfg.get("experience_filter", "")
        search_url += search_cfg.get("sort_by_date", "")

        try:
            await self.page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
            await self.human.think("long")
            await self.human.close_popup(self.platform["login"].get("popup_close", []))
            
            # 2. Select checkboxes for jobs
            checkbox_sel = bulk_cfg.get("checkbox_selector")
            disabled_cls = bulk_cfg.get("disabled_label_class")
            if not checkbox_sel:
                return 0

            # Wait for checkboxes to appear
            try:
                await self.page.wait_for_selector(checkbox_sel, timeout=10000)
            except Exception:
                print("   ⚠️ No bulk checkboxes found after timeout.")
                return 0

            checkboxes = await self.page.locator(checkbox_sel).all()
            if not checkboxes:
                print("   ⚠️ No bulk checkboxes found.")
                return 0

            # Limited by count_needed and max_batch
            max_batch = bulk_cfg.get("max_batch", 20)
            to_select = min(count_needed, max_batch)

            print(f"   ☑️ Selecting up to {to_select} jobs for bulk apply...")
            selected_count = 0
            for i in range(len(checkboxes)):
                if selected_count >= to_select:
                    break
                try:
                    cb = checkboxes[i]
                    
                    # Smart check: skip if parent label is disabled (Material UI pattern)
                    is_disabled = False
                    if disabled_cls:
                        is_disabled = await cb.evaluate(f"""(el, cls) => {{
                            const label = el.closest('label');
                            return label && label.classList.contains(cls);
                        }}""", disabled_cls)
                    
                    if is_disabled:
                        continue

                    if await cb.is_visible() and not await cb.is_checked():
                        # Scroll into view if needed
                        await cb.scroll_into_view_if_needed()
                        await cb.click()
                        selected_count += 1
                        await asyncio.sleep(0.3)
                except Exception:
                    continue

            if selected_count == 0:
                print("   ⚠️ No jobs were eligible/selected for bulk apply.")
                return 0

            if dry_run:
                print(f"   🏷️ [DRY RUN] Would click '{bulk_cfg.get('submit_selector')}' now.")
                return selected_count

            # 3. Click Apply All
            submit_sel = bulk_cfg.get("submit_selector")
            # Multiple possible selectors for the bulk apply button
            submit_selectors = [
                submit_sel,
                "button:has-text('Apply All')",
                ".MuiButton-root:has-text('Apply All')",
                "button.MuiButton-outlinedPrimary:has-text('Apply All')",
                "div[style*='bottom'] button:has-text('Apply')", # Sticky footer button
            ]
            
            submit_btn = None
            for s in submit_selectors:
                if not s: continue
                try:
                    btn = self.page.locator(s).first
                    if await btn.is_visible(timeout=5000):
                        submit_btn = btn
                        break
                except Exception:
                    continue

            if submit_btn:
                print(f"   🚀 Clicking bulk apply button...")
                # Use direct click with force=True for sticky/footer buttons
                await submit_btn.click(force=True, timeout=15000)
                await asyncio.sleep(5) # Wait for processing
                
                # Check for success
                apply_cfg = self.platform.get("apply", {})
                success_indicators = apply_cfg.get("success_indicators", [])
                
                success = False
                # If button is gone, that's a good sign
                try:
                    if not await submit_btn.is_visible(timeout=3000):
                        success = True
                except Exception:
                    success = True # Error checking visibility likely means it's gone
                
                if not success:
                    if "success" in self.page.url.lower() or "applied" in self.page.url.lower():
                        success = True
                    else:
                        for sel in success_indicators:
                            try:
                                if await self.page.locator(sel).first.is_visible(timeout=3000):
                                    success = True
                                    break
                            except Exception:
                                continue
                
                if success:
                    print(f"   ✅ Bulk apply successful! Applied to ~{selected_count} jobs.")
                    return selected_count

            print("   ⚠️ Bulk apply may have failed (button not found or click unsuccessful).")
            return 0
        except Exception as e:
            print(f"   ❌ Bulk apply error: {e}")
            return 0

    async def _extract_job_info(self, card, search_cfg: dict) -> dict:
        """Extract job info from a card using config selectors."""
        info = {}
        base = self.platform["base_url"]

        # Title + URL
        title_sel = search_cfg.get("title_selector", "")
        if title_sel:
            title_el = await card.query_selector(title_sel)
            if title_el:
                raw_title = (await title_el.inner_text()).strip()
                # If title looks like a UUID (Dice sometimes has this), try aria-label or title attribute
                import re
                if not raw_title or re.match(r'^[0-9A-Fa-f\s\-]{20,}$', raw_title):
                    aria = await title_el.get_attribute("aria-label")
                    if aria: raw_title = aria.replace("Job Details for ", "").strip()
                    else:
                        title_attr = await title_el.get_attribute("title")
                        if title_attr: raw_title = title_attr
                
                info["title"] = raw_title
                href = await title_el.get_attribute(search_cfg.get("link_attr", "href"))
                if href:
                    info["url"] = href if href.startswith("http") else f"{base}{href}"

        # Fallback: Check for meta tags (itemprop="url", itemprop="name")
        if not info.get("url"):
            meta_url = await card.query_selector("meta[itemprop='url']")
            if meta_url:
                href = await meta_url.get_attribute("content")
                if href:
                    info["url"] = href if href.startswith("http") else f"{base}{href}"
        
        if not info.get("title"):
            meta_name = await card.query_selector("meta[itemprop='name']")
            if meta_name:
                info["title"] = await meta_name.get_attribute("content")
            elif info.get("url"):
                # Parse title from URL slug if possible
                slug = info["url"].split("/")[-1] or info["url"].split("/")[-2]
                info["title"] = slug.replace("-", " ").title()

        if not info.get("title"):
            # Use outerHTML to capture attributes on the card container itself
            html = await self.page.evaluate("(el) => el.outerHTML", card)
            # Brutal Regex to find ANY Instahyre or generic job link
            # Match href=".../job-something-something/" or ng-href="..."
            import re
            url_match = re.search(r'(?:href|ng-href)="([^"]*/job-?[^"]*)"', html)
            if url_match:
                href = url_match.group(1)
                info["url"] = href if href.startswith("http") else f"{base}{href}"
                
                # Parse title from URL slug, e.g., /job-388395-staff-engineer/...
                slug = href.split('/')[-2] if href.endswith('/') else href.split('/')[-1]
                # Convert slug to title format
                for prefix in ["job-", "internship-"]:
                    if slug.startswith(prefix):
                        slug = slug[len(prefix):]
                
                # Remove trailing IDs or '-at-company'
                if "-at-" in slug:
                    slug = slug.split("-at-")[0]
                
                # Strip numerical IDs at start
                parts = slug.split("-")
                if parts and parts[0].isdigit():
                    parts = parts[1:]
                
                info["title"] = " ".join(parts).title()
            else:
                return {} # Still failed

        if not info.get("title"):
            return {}

        # Company
        comp_sel = search_cfg.get("company_selector", "")
        if comp_sel:
            comp_el = await card.query_selector(comp_sel)
            if comp_el:
                info["company"] = (await comp_el.inner_text()).strip()

        # Location
        loc_sel = search_cfg.get("location_selector", "")
        if loc_sel:
            loc_el = await card.query_selector(loc_sel)
            if loc_el:
                info["location"] = (await loc_el.inner_text()).strip()

        # Salary
        sal_sel = search_cfg.get("salary_selector", "")
        if sal_sel:
            sal_el = await card.query_selector(sal_sel)
            if sal_el:
                info["salary"] = (await sal_el.inner_text()).strip()

        # Skills
        skill_sel = search_cfg.get("skills_selector", "")
        if skill_sel:
            skill_els = await card.query_selector_all(skill_sel)
            if skill_els:
                info["skills"] = [(await s.inner_text()).strip() for s in skill_els[:8]]

        return info

    # ── Apply ─────────────────────────────────────────────────────────────

    async def apply_to_job(self, job: dict, dry_run: bool = False) -> bool:
        """Navigate to job page and apply using config selectors."""
        title = job.get("title", "Unknown")
        company = job.get("company", "Unknown")
        url = job.get("url", "")
        apply_cfg = self.platform.get("apply", {})

        print(f"\n📋 {'[DRY RUN] ' if dry_run else ''}Applying: {title[:50]}...")
        print(f"   🏢 Company: {company}")
        print(f"   🔗 {url[:80]}...")

        try:
            apply_cfg = self.platform["apply"]
            modal_trigger = apply_cfg.get("modal_trigger_selector")
            job_url = job.get("url", "")
            
            if modal_trigger:
                print(f"   🪟 Opening SPA Modal using card index {job.get('_card_index')}")
                search_cfg = self.platform.get("search", {})
                job_card_selector = search_cfg.get("job_card_selector", "")
                if not job_card_selector:
                    print("   ❌ Error: job_card_selector not defined for modal trigger.")
                    return False

                # Wait for cards to be present again (resilience against re-renders)
                try:
                    await self.page.wait_for_selector(job_card_selector, timeout=10000)
                except Exception:
                    print(f"   ❌ Error: job cards ({job_card_selector}) not found for modal trigger.")
                    return False

                cards = await self.page.query_selector_all(job_card_selector)
                idx = job.get("_card_index", 0)
                if idx < len(cards):
                    target_card = cards[idx]
                    # Scroll card into view to be sure
                    try:
                        await target_card.scroll_into_view_if_needed()
                    except Exception:
                        pass
                    
                    trigger_btn = await target_card.query_selector(modal_trigger)
                    if trigger_btn:
                        await self.human.click_element(trigger_btn)
                        await asyncio.sleep(2)  # Wait for modal to render
                    else:
                        print("   ❌ Error: modal trigger button not found on card.")
                        return False
                else:
                    print(f"   ❌ Error: card index {idx} out of bounds (found {len(cards)} cards).")
                    return False
            else:
                if not job_url:
                    print("   ❌ Error: invalid url for direct navigation.")
                    return False
                # Navigate to job page!
                print(f"   🔗 Navigating to {job_url}")
                await self.page.goto(job_url, wait_until="domcontentloaded", timeout=25000)
            
            # Close popups
            await self.human.close_popup(
                self.platform["login"].get("popup_close", [])
            )

            # Check if we were redirected to a guest page or if session was lost
            guest_sel = self.platform["login"].get("guest_indicator")
            if guest_sel:
                try:
                    guest_el = self.page.locator(guest_sel).first
                    if await guest_el.is_visible(timeout=5000):
                        print(f"   ⚠️ Session lost or Not Logged In! Guest indicator detected on job page.")
                        if await self.login():
                            if not modal_trigger:
                                print(f"   🔄 Returning to job page: {job_url}")
                                await self.page.goto(job_url, wait_until="domcontentloaded", timeout=25000)
                                await self.human.think("medium")
                                await self.human.close_popup(self.platform["login"].get("popup_close", []))
                            else:
                                # For modal-based, we probably need to handle it differently, 
                                # but usually modal triggers happen on the search page where login was already checked.
                                pass
                        else:
                            print("   ❌ Re-login failed. Skipping this job.")
                            return False
                except Exception as e:
                    print(f"   ⚠️ Session check error: {e}")


            # Read the job description naturally
            await self.human.warmup_browse()

            # Extract contacts from JD
            await self._extract_contacts(title, company, url)

            # Check if already applied (Narrow check to the ACTUAL apply button)
            is_already_applied = False
            for text in apply_cfg.get("already_applied", []):
                try:
                    # Attempt to find the apply button directly first
                    for sel in apply_cfg.get("apply_button", []):
                        btn = self.page.locator(sel).first
                        if await btn.is_visible(timeout=2000):
                            btn_text = (await btn.inner_text()).lower()
                            if text.lower() in btn_text:
                                print(f"   ⏭️ The Apply button already says '{text}'. Skipping.")
                                return False
                    
                    # Fallback: strict exact text check for status badges
                    # We use text='...' for exact match (case sensitive in playwright by default)
                    # To be safer, we check for 'Applied' as a standalone text element
                    el = self.page.locator(f"text='{text}'").first
                    if await el.is_visible(timeout=1000):
                         # Final verification: is this a status element or a generic paragraph?
                         # Stricter check: if it's on a button, a span with status-like class, or h1-h6
                         tag = await el.evaluate("el => el.tagName.toLowerCase()")
                         classes = (await el.get_attribute("class") or "").lower()
                         is_status_el = tag in ["button", "a", "h1", "h2", "h3", "h4", "h5", "h6", "strong", "b"] or \
                                      any(word in classes for word in ["status", "badge", "indicator", "label", "button"])
                         
                         if is_status_el:
                             # Check if an apply button STILL exists. If yes, maybe this 'Applied' belongs to a sidebar/similar job.
                             apply_btn_visible = False
                             for sel in apply_cfg.get("apply_button", []):
                                 if await self.page.locator(sel).first.is_visible(timeout=500):
                                     apply_btn_visible = True
                                     break
                             
                             if not apply_btn_visible:
                                 print(f"   ⏭️ No Apply button found but '{text}' status detected. Skipping.")
                                 return False
                             else:
                                 print(f"   ℹ️ Found '{text}' indicator but an Apply button is also visible. Ignoring status.")
                         else:
                             print(f"   ℹ️ Found '{text}' in generic element ({tag}). Ignoring to avoid false positive.")
                except Exception:
                    pass

            # Find the Apply button
            apply_btn = None
            for sel in apply_cfg.get("apply_button", []):
                try:
                    btn = self.page.locator(sel).first
                    if await btn.is_visible(timeout=2000):
                        btn_text = (await btn.inner_text()).strip().lower()
                        # Check for external redirect based on text OR attributes
                        is_external = any(
                            ind.lower() in btn_text
                            for ind in apply_cfg.get("external_indicators", [])
                        )
                        
                        # Dice specific: check if it's a redirect-to-ATS link
                        if not is_external and self.platform_name == "dice":
                            href = (await btn.get_attribute("href") or "").lower()
                            html = await btn.evaluate("el => el.outerHTML")
                            if "start-apply" in href or "svg" in html.lower():
                                is_external = True

                        if is_external:
                            if config.allow_external_apply:
                                print(f"   🌐 External apply detected (redirect/icon). Launching External ATS Engine...")
                                # Click the external button — it will open a new tab
                                if dry_run:
                                    print(f"   🏷️ [DRY RUN] Would open external site and fill form.")
                                new_page = None
                                try:
                                    # Get all current open pages
                                    pages_before = len(self.page.context.pages)
                                    
                                    # Click the external button
                                    # Use force=True for Dice to bypass potential UI overlays (like cookie banners)
                                    if self.platform_name == "dice":
                                        await btn.click(force=True, timeout=5000)
                                    else:
                                        await self.human.click_element(btn)
                                        
                                    await asyncio.sleep(4) # Give it time to open the tab and start loading
                                    
                                    # Check if a new page was opened
                                    current_pages = self.page.context.pages
                                    if len(current_pages) > pages_before:
                                        # A new tab was opened, grab the latest one
                                        new_page = current_pages[-1]
                                        await new_page.wait_for_load_state("domcontentloaded", timeout=15000)
                                        await asyncio.sleep(2)
                                        await new_page.wait_for_load_state("networkidle", timeout=15000)
                                    else:
                                        # Fallback: if no new page was opened, maybe it's an <a> tag we can just navigate to
                                        href_attr = await btn.get_attribute("href")
                                        if href_attr and not href_attr.startswith("#"):
                                            print(f"   ℹ️ Click failed to open tab. Navigating directly to: {href_attr}")
                                            # If it's relative, make it absolute
                                            target_url = href_attr if href_attr.startswith("http") else f"https://www.dice.com{href_attr}"
                                            await self.page.goto(target_url, wait_until="networkidle", timeout=30000)
                                            new_page = self.page
                                        
                                except Exception as e:
                                    print(f"   ⚠️ Navigation error: {e}")
                                    pass
                                    
                                # If a new page wasn't opened, check if the current page navigated instead
                                if not new_page:
                                    current_url = self.page.url
                                    # Very basic heuristic: if URL is no longer the job board, it navigated
                                    if self.platform not in current_url.lower():
                                        new_page = self.page
                                        await new_page.wait_for_load_state("networkidle", timeout=10000)
                                    else:
                                        print("   ⚠️ External apply click did not open a new tab or navigate. Using current page.")

                                ext_page = new_page if new_page else self.page
                                ext_human = HumanSimulator(ext_page)

                                success = await external_engine.fill_and_submit(
                                    ext_page, job, ext_human, dry_run=dry_run,
                                )

                                if new_page:
                                    try:
                                        await new_page.close()
                                    except Exception:
                                        pass

                                if success:
                                    print(f"   ✅ External apply completed for {title[:40]}!")
                                    job_filter.mark_applied(
                                        url=url, title=title, company=company,
                                        platform=self.platform,
                                        salary_text=job.get("salary", ""),
                                        extra={"apply_type": "external", "ats": external_engine.ats_name},
                                    )
                                else:
                                    print(f"   ❌ External apply failed.")
                                return success
                            else:
                                print(f"   ⏭️ External apply (company site). Skipping (disabled).")
                                return False
                        apply_btn = btn
                        break
                except Exception:
                    continue

            if not apply_btn:
                # AI Fallback: try to find any apply-like button via CSS or Vision API
                apply_btn = await self._ai_find_apply_button()
                if not apply_btn:
                    print(f"   ⚠️ No Apply button found. Skipping.")
                    return False

            if dry_run:
                print(f"   🏷️ [DRY RUN] Would click Apply here. Stopping.")
                return True

            # Multi-Tab Context Switching Handling
            new_page = None
            
            # Dismiss any overlays/popups before clicking (e.g. Dice cookie consent)
            login_cfg = self.platform.get("login", {})
            for popup_sel in login_cfg.get("popup_close", []):
                try:
                    popup_btn = self.page.locator(popup_sel).first
                    if await popup_btn.is_visible(timeout=500):
                        await popup_btn.click(timeout=2000)
                        await asyncio.sleep(0.5)
                except Exception:
                    continue

            try:
                # Initiate the wait for a new tab
                page_promise = asyncio.create_task(self.page.context.wait_for_event('page', timeout=5000))
                
                print(f"   🖱️ Clicking apply button...")
                # Try clicking
                if self.platform_name in ["dice", "instahyre"]:
                    await apply_btn.scroll_into_view_if_needed()
                    await apply_btn.click(force=True, timeout=5000)
                else:
                    try:
                        await self.human.click_element(apply_btn)
                    except Exception as ce:
                        print(f"   ⚠️ Natural click failed, using force click: {ce}")
                        await apply_btn.click(force=True, timeout=5000)
                
                await asyncio.sleep(2)  # Give the site a tiny moment to process the click

                # Wait for the potential new page (will timeout if no new page)
                try:
                    new_page = await page_promise
                except Exception:
                    pass # Expected if no new tab was opened
                    
            except Exception as e:
                print(f"   ❌ Critical error during apply click: {e}")
                return False

            original_page = self.page
            if new_page:
                print("   🔄 New tab opened. Switching context to new tab...")
                await new_page.wait_for_load_state("domcontentloaded")
                self.page = new_page
                self.human.page = new_page

            await self.human.think("medium")

            # Special Handling for Dice Interstitial "Match Score" Stage
            if self.platform_name == "dice":
                try:
                    # Look for secondary Easy Apply button that might appear in a modal or after a scroll
                    dice_match_apply = self.page.locator("button:has-text('Easy Apply'), a:has-text('Easy Apply'), button:has-text('Apply Now'), a:has-text('Apply Now'), [data-cy='apply-button']").first
                    if await dice_match_apply.is_visible(timeout=3000):
                        btn_text = (await dice_match_apply.inner_text()).lower()
                        if "applied" not in btn_text:
                            print("   🎲 Dice Match Score screen detected. Clicking secondary Easy Apply...")
                            await dice_match_apply.click(force=True, timeout=5000)
                            await self.human.think("medium")
                except Exception:
                    pass

            # Handle post-click flow (forms, questions, etc.)
            success = await self._handle_apply_flow(job, apply_cfg)

            # Cleanup tab and switch back context
            if new_page:
                 await self.page.close()
                 self.page = original_page
                 self.human.page = original_page

            if success:
                print(f"   ✅ Successfully applied to {title[:40]} at {company}!")
                job_filter.mark_applied(
                    url=url, title=title, company=company,
                    platform=self.platform_name,
                    salary_text=job.get("salary", ""),
                )
                return True
            else:
                print(f"   ⚠️ Apply flow may not have completed for {title[:40]}")
                return False

        except Exception as e:
            print(f"   ❌ Error applying: {e}")
            return False

    async def _ai_find_apply_button(self):
        """AI Fallback: find apply button by DOM analysis or Vision API."""
        try:
            # Look for any button/link with apply-related text
            candidates = [
                "button:has-text('Apply Now')",
                "a:has-text('Apply Now')",
                "button:has-text('Easy Apply')",
                "a:has-text('Easy Apply')",
                "button:has-text('Apply')",
                "a:has-text('Apply')",
                "button:has-text('Submit Application')",
                "input[type='submit'][value*='Apply' i]",
                "[role='button']:has-text('Apply')",
                "a[href*='apply']",
            ]
            for sel in candidates:
                try:
                    btn = self.page.locator(sel).first
                    if await btn.is_visible(timeout=1500):
                        return btn
                except Exception:
                    continue
        except Exception:
            pass
            
        # Vision Fallback (Gemini)
        print("   👁️ Selectors failed. Falling back to Gemini Vision API...")
        try:
            screenshot = await self.page.screenshot()
            vision_hint = await ai_brain.analyze_vision_selector(screenshot, "Apply button")
            if vision_hint:
                print(f"   🧠 Vision says: {vision_hint}")
                # Try locating by text returned from Gemini
                potential_texts = [vision_hint.strip(), "Apply", "Apply Now", "Quick Apply"]
                for t in potential_texts:
                    try:
                        btn = self.page.locator(f"text='{t}'").first
                        if await btn.is_visible(timeout=1500):
                            return btn
                        btn2 = self.page.locator(f"button:has-text('{t}')").first
                        if await btn2.is_visible(timeout=1500):
                            return btn2
                    except Exception:
                        continue
        except Exception as e:
            print(f"   ⚠️ Vision fallback failed: {e}")
            
        return None

    async def _handle_apply_flow(self, job: dict, apply_cfg: dict) -> bool:
        """Handle post-click apply flow — recursive loop for multi-page forms, questions, uploads."""
        try:
            await asyncio.sleep(2)
            
            # Recursive Loop for Multi-Page ATS (Max 6 pages to avoid infinite loops)
            max_pages = 6
            for page_idx in range(max_pages):
            
                # Check for immediate success
                for sel in apply_cfg.get("success_indicators", []):
                    try:
                        if await self.page.locator(sel).first.is_visible(timeout=3000):
                            return True
                    except Exception:
                        continue

                # Handle form fields
                form_cfg = apply_cfg.get("form_fields", {})

                # Resume upload (only if on a page with upload)
                resume_sel = form_cfg.get("resume_upload", "")
                if resume_sel and config.resume_path:
                    try:
                        upload = self.page.locator(resume_sel).first
                        if await upload.is_visible(timeout=1000):
                            resume_abs = os.path.abspath(config.resume_path)
                            if os.path.exists(resume_abs):
                                await upload.set_input_files(resume_abs)
                                print(f"   📄 Resume uploaded")
                                await self.human.think("quick")
                    except Exception:
                        pass

                made_progress = False

                # Cover letter
                cover_sel = form_cfg.get("cover_letter", "")
                if cover_sel:
                    try:
                        cover_field = self.page.locator(cover_sel).first
                        if await cover_field.is_visible(timeout=1000):
                            jd = f"{job.get('title', '')} at {job.get('company', '')}"
                            letter = await ai_brain.generate_cover_letter(jd)
                            if letter:
                                await cover_field.click()
                                await self.page.keyboard.press("Control+a")
                                await self.page.keyboard.press("Backspace")
                                for char in letter:
                                    await self.page.keyboard.type(char)
                                    await asyncio.sleep(random.uniform(0.01, 0.04))
                                print(f"   📝 Cover letter added ({len(letter)} chars)")
                                made_progress = True
                    except Exception:
                        pass

                # Handle text input questions
                max_q = 8
                for _ in range(max_q):
                    handled = await self._handle_question(job)
                    if not handled:
                        break
                    made_progress = True
                    await self.human.think("medium")

                # Find and click Submit/Continue/Next
                clicked_next = False
                
                # Careful with generic submit buttons! Only use broad selectors if we actually filled out part of a form
                submit_selectors = [
                    "button:has-text('Submit Application')",
                    "button:has-text('Submit')",
                    "button:has-text('Apply')",
                    "button:has-text('Continue')",
                    "button:has-text('Next')",
                    "button:has-text('Save')",
                    "button:has-text('Done')",
                    "button:has-text('Send')"
                ]
                
                if made_progress:
                    submit_selectors.append("button[type='submit']")
                    submit_selectors.append("input[type='submit']")
                for sel in submit_selectors:
                    try:
                        btn = self.page.locator(sel).first
                        if await btn.is_visible(timeout=1500) and await btn.is_enabled():
                            # If it's a generic "Submit", it might be a search bar submit. Double check class/id if possible, or assume it's right.
                            await self.human.click_element(btn)
                            await self.human.think("medium")
                            try:
                                await self.human.wait_for_navigation(timeout=8000)
                            except Exception:
                                pass # Form might be AJAX
                            clicked_next = True
                            break
                    except Exception:
                        continue
                        
                if not clicked_next:
                    # No next button found, form likely complete or stuck
                    break

            # Final success check (Strict)
            await asyncio.sleep(4)

            # Check for success indicators (selectors)
            for sel in apply_cfg.get("success_indicators", []):
                try:
                    target_el = self.page.locator(sel).first
                    if await target_el.is_visible(timeout=5000):
                        print(f"   ✨ Success indicator found: {sel}")
                        return True
                except Exception:
                    continue
            
            # Fallback: Check if the Apply button itself now says "Applied"
            for sel in apply_cfg.get("apply_button", []):
                try:
                    btn = self.page.locator(sel).first
                    if await btn.is_visible(timeout=2000):
                        btn_text = (await btn.inner_text()).lower()
                        for applied_text in apply_cfg.get("already_applied", ["applied"]):
                            if applied_text.lower() in btn_text:
                                print(f"   ✨ Success confirmed: Button text changed to '{btn_text}'")
                                return True
                except Exception:
                    continue
            
            # URL-based success check
            current_url = self.page.url.lower()
            if any(word in current_url for word in ["success", "complete", "submitted", "done"]):
                print(f"   ✨ Success confirmed via URL: {current_url}")
                return True

            print("   ⚠️ Application may not have completed (no success indicators found).")
            return False

        except Exception as e:
            print(f"   ⚠️ Apply flow error: {e}")
            return False

    async def _handle_question(self, job: dict) -> bool:
        """Handle a single form question (text, radio, dropdown)."""
        try:
            # Find question text
            question_el = await self.page.query_selector(
                "label, .form-label, [class*='question'], [class*='ques']"
            )
            if not question_el:
                return False

            q_text = (await question_el.inner_text()).strip()
            if not q_text or len(q_text) < 5:
                return False
                
            # Heuristic to ignore non-question generic labels on the page
            q_lower = q_text.lower()
            bogus_keywords = ["search", "newsletter", "subscribe", "company", "login", "password"]
            if any(k in q_lower for k in bogus_keywords) and "?" not in q_text:
                return False

            print(f"   ❓ Question: {q_text[:60]}...")

            # Text input
            text_input = await self.page.query_selector(
                "input[type='text']:visible, textarea:visible, "
                "[class*='answer'] input:visible"
            )
            if text_input and await text_input.is_visible():
                answer = ai_brain.answer_standard_field(q_text)
                if not answer:
                    answer = await ai_brain.answer_question(
                        q_text,
                        job_context=f"{job.get('title', '')} at {job.get('company', '')}",
                    )
                if answer:
                    await text_input.click()
                    await self.page.keyboard.press("Control+a")
                    await self.page.keyboard.press("Backspace")
                    for char in answer:
                        await self.page.keyboard.type(char)
                        await asyncio.sleep(random.uniform(0.02, 0.06))
                    print(f"   💬 Answered: {answer[:50]}...")

                    # Submit
                    try:
                        send_btn = self.page.locator(
                            "button:has-text('Next'), button:has-text('Submit'), "
                            "button:has-text('Send'), button[type='submit']"
                        ).first
                        if await send_btn.is_visible(timeout=2000):
                            await self.human.click_element(send_btn)
                        else:
                            await self.page.keyboard.press("Enter")
                    except Exception:
                        await self.page.keyboard.press("Enter")
                    return True

            # Radio buttons
            radio_opts = await self.page.query_selector_all(
                "input[type='radio'], [class*='option'] input"
            )
            if radio_opts:
                options_text = []
                for opt in radio_opts:
                    parent = await opt.evaluate_handle(
                        "el => el.closest('label') || el.parentElement"
                    )
                    if parent:
                        text = await parent.inner_text()
                        options_text.append(text.strip())

                best = ai_brain.match_dropdown_option(options_text, q_text)
                if best:
                    for i, opt in enumerate(radio_opts):
                        parent = await opt.evaluate_handle(
                            "el => el.closest('label') || el.parentElement"
                        )
                        if parent:
                            text = await parent.inner_text()
                            if text.strip() == best:
                                await opt.click()
                                print(f"   🔘 Selected: {best}")
                                break
                    return True

            # Dropdown
            select_el = await self.page.query_selector("select:visible")
            if select_el:
                options = await select_el.query_selector_all("option")
                opt_texts = [(await o.inner_text()).strip() for o in options if (await o.inner_text()).strip()]
                best = ai_brain.match_dropdown_option(opt_texts, q_text)
                if best:
                    await self.page.select_option("select:visible", label=best)
                    print(f"   📝 Selected dropdown: {best}")
                    return True

            return False

        except Exception as e:
            print(f"   ⚠️ Question error: {e}")
            return False

    async def _extract_contacts(self, title: str, company: str, url: str):
        """Extract emails and phone numbers from the job page."""
        try:
            page_text = await self.page.locator("body").inner_text()
            contacts = contact_extractor.extract_from_text(page_text)
            if contacts["emails"] or contacts["phones"]:
                contact_extractor.save_contact(
                    contacts,
                    job_title=title,
                    company=company,
                    url=url,
                    platform=self.platform_name,
                )
        except Exception:
            pass

    # ── Main Runner ───────────────────────────────────────────────────────

    async def run(
        self,
        keywords: list[str] = None,
        max_applies: int = None,
        headless: bool = False,
        dry_run: bool = False,
    ) -> dict:
        """Run the full apply flow for the platform."""
        p_type = self.platform.get("type")

        if p_type == TYPE_FREELANCE:
            print(f"⚠️ {self.name} is a freelance platform. Use freelance_apply_engine instead.")
            return {"platform": self.platform_name, "applied": 0, "skipped": 0}

        if p_type == TYPE_PROFILE_ONLY:
            note = self.platform.get("note", "Requires screening.")
            print(f"ℹ️ {self.name}: {note}")
            print(f"   Profile-only platform. Attempting login + basic actions.")

        platform_limit = self.platform.get("daily_limit")
        max_applies = max_applies or platform_limit or config.max_applies_per_session
        if not keywords:
            all_titles = list(config.job_titles)
            shuffle(all_titles)
            num_kw = max(5, (max_applies // 2) + 2)
            keywords = all_titles[:num_kw]

        print("=" * 60)
        print(f"  🤖 OmniAgent — {self.name} Bot ({'DRY RUN' if dry_run else 'LIVE'})")
        print(f"  📊 Max applies: {max_applies} | Keywords: {len(keywords)}")
        print(f"  🕵️ Mode: {'HEADLESS' if headless else 'VISIBLE'}")
        print(f"  🎯 Keywords: {', '.join(keywords[:5])}{'...' if len(keywords) > 5 else ''}")
        print("=" * 60)

        job_filter.reset_session()
        total_applied = 0
        total_skipped = 0
        self.visited_urls = set()

        pw, _, context, page = await create_stealth_browser(
            self.platform_name, headless=headless
        )
        self.page = page
        self.human = HumanSimulator(page)

        try:
            if not await self.login():
                print(f"❌ Failed to login to {self.name}. Aborting.")
                return {"platform": self.platform_name, "applied": 0, "skipped": 0}

            await self.human.warmup_browse()

            for keyword in keywords:
                if total_applied >= max_applies:
                    print(f"\n🎯 Reached max applies ({max_applies}). Stopping.")
                    break

                # Check for bulk apply
                bulk_cfg = self.platform.get("bulk_apply", {})
                if bulk_cfg.get("enabled") and total_applied < max_applies:
                    bulk_count = await self._handle_bulk_apply(keyword, max_applies - total_applied, dry_run)
                    total_applied += bulk_count
                    if total_applied >= max_applies:
                        break
                    # If we did bulk apply, we might want to skip the individual loop or just continue
                    # For Hirist, the bulk apply handles the current page, so we search again or continue
                    continue

                jobs = await self.search_jobs(keyword)

                for job in jobs:
                    if total_applied >= max_applies:
                        break

                    url = job.get("url", "")
                    title = job.get("title", "")
                    company = job.get("company", "")
                    salary = job.get("salary", "")

                    # URL dedup
                    url_key = url.split("?")[0].lower()
                    if url_key in self.visited_urls:
                        continue
                    self.visited_urls.add(url_key)

                    # Filter
                    should, reason = job_filter.should_apply(
                        url=url, title=title, company=company,
                        salary_text=salary, is_easy_apply=True,
                        max_daily_limit=platform_limit,
                    )
                    if not should:
                        print(f"   ⏭️ Skipping: {title[:40]}... — {reason}")
                        total_skipped += 1
                        continue

                    success = await self.apply_to_job(job, dry_run=dry_run)
                    if success:
                        total_applied += 1
                        # Re-check daily limit after each single apply if needed
                        if platform_limit and config.today_apply_count() >= platform_limit:
                            print(f"\n🎯 Platform daily limit reached ({platform_limit}). Stopping.")
                            break

                    if total_applied < max_applies:
                        await self.human.between_jobs()

                if total_applied < max_applies:
                    await self.human.think("deep")

        except Exception as e:
            print(f"\n❌ {self.name} bot error: {e}")

        finally:
            await context.close()
            await pw.stop()

        stats = job_filter.get_session_stats(max_daily_limit=platform_limit)
        print(f"\n{'=' * 60}")
        print(f"  📊 {self.name} Session Summary")
        print(f"  ✅ Applied: {total_applied}")
        print(f"  ⏭️ Skipped: {total_skipped}")
        print(f"  📅 Today total: {stats['today_total']}/{stats['daily_limit']}")
        print(f"{'=' * 60}")

        return {
            "platform": self.platform_name,
            "applied": total_applied,
            "skipped": total_skipped,
            "today_total": stats["today_total"],
        }


# ── CLI ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="OmniAgent Universal Job Bot")
    parser.add_argument("platform", help="Platform name (e.g., timesjobs, glassdoor, shine)")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--keywords", type=str, help="Comma-separated keywords")
    parser.add_argument("--max", type=int, default=8)
    args = parser.parse_args()

    kw = [k.strip() for k in args.keywords.split(",")] if args.keywords else None

    try:
        engine = UniversalApplyEngine(args.platform)
        asyncio.run(engine.run(
            keywords=kw,
            max_applies=args.max,
            headless=args.headless,
            dry_run=args.dry_run,
        ))
    except KeyboardInterrupt:
        print("\n👋 Bot stopped by user.")
