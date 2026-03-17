"""
freelance_apply_engine.py
─────────────────────────
OmniAgent Freelance Proposal Engine.
Handles platforms where you submit PROPOSALS/BIDS instead of 1-click apply.
Supports: Upwork, Freelancer, Fiverr (buyer requests), FlexJobs.

Features:
  • AI-generated personalized proposals per project
  • Smart pricing based on project description
  • Connect/bid cost awareness (Upwork connects, Freelancer bids)
  • Skills matching before bidding

Usage:
    from tools.freelance_apply_engine import FreelanceApplyEngine
    engine = FreelanceApplyEngine("upwork")
    await engine.run(max_proposals=3, dry_run=True)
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
from tools.platform_registry import get_platform, get_freelance_platforms
from tools.stealth_browser import create_stealth_browser
from tools.human_simulator import HumanSimulator
from tools.job_ai_brain import ai_brain
from tools.job_filter_engine import job_filter
from tools.contact_extractor import contact_extractor


class FreelanceApplyEngine:
    """AI-powered freelance proposal/bid engine."""

    def __init__(self, platform_name: str):
        self.platform_name = platform_name.lower()
        self.platform = get_platform(platform_name)
        if not self.platform:
            raise ValueError(f"Unknown platform: {platform_name}")
        self.name = self.platform["name"]
        self.page = None
        self.human = None
        self.visited_urls = set()

    # ── Login (reuse universal pattern) ───────────────────────────────────

    async def login(self) -> bool:
        """Login to freelance platform."""
        login_cfg = self.platform["login"]
        print(f"🔐 {self.name}: Checking login status...")

        try:
            await self.page.goto(
                self.platform["base_url"],
                wait_until="domcontentloaded", timeout=30000
            )
            await self.human.think("medium")
            await self.human.close_popup(login_cfg.get("popup_close", []))

            # Check if already logged in
            success_sel = login_cfg.get("success_indicator", "")
            if success_sel:
                try:
                    if await self.page.locator(success_sel).first.is_visible(timeout=5000):
                        print(f"   ✅ Already logged in to {self.name}!")
                        return True
                except Exception:
                    pass

            email = os.environ.get(self.platform.get("env_email", ""), "")
            password = os.environ.get(self.platform.get("env_password", ""), "")

            if not email or not password:
                print(f"   ⚠️ No credentials for {self.name}.")
                return False

            print(f"   🔑 Logging in...")
            await self.page.goto(login_cfg["url"], wait_until="domcontentloaded", timeout=30000)
            await self.human.think("long")
            await self.human.close_popup(login_cfg.get("popup_close", []))

            # Two-step login (Upwork)
            if login_cfg.get("two_step"):
                # Email first
                email_sel = login_cfg["email_selector"]
                await self.page.locator(email_sel).first.wait_for(state="visible", timeout=10000)
                await self.human.type_like_human(email_sel, email, clear_first=True)
                submit_sel = login_cfg["submit_selector"]
                await self.human.click_element(self.page.locator(submit_sel).first)
                await self.human.think("long")

                # Password
                pwd_sel = login_cfg["password_selector"]
                await self.page.locator(pwd_sel).first.wait_for(state="visible", timeout=10000)
                await self.human.type_like_human(pwd_sel, password, clear_first=True)
                await self.human.click_element(self.page.locator(submit_sel).first)
            else:
                email_sel = login_cfg["email_selector"]
                await self.page.locator(email_sel).first.wait_for(state="visible", timeout=10000)
                await self.human.type_like_human(email_sel, email, clear_first=True)
                await self.human.type_like_human(login_cfg["password_selector"], password, clear_first=True)
                await self.human.click_element(
                    self.page.locator(login_cfg["submit_selector"]).first
                )

            await self.human.wait_for_navigation(timeout=20000)
            await self.human.think("long")
            await self.human.close_popup(login_cfg.get("popup_close", []))

            if "login" not in self.page.url.lower():
                print(f"   ✅ Login successful!")
                return True

            print(f"   ❌ Login may have failed.")
            return False

        except Exception as e:
            print(f"   ❌ Login error: {e}")
            return False

    # ── Search Projects ───────────────────────────────────────────────────

    async def search_projects(self, keyword: str) -> list[dict]:
        """Search for freelance projects/gigs."""
        search_cfg = self.platform.get("search", {})
        url_template = search_cfg.get("url_template", "")

        if not url_template:
            return []

        print(f"\n🔍 {self.name}: Searching for '{keyword}'...")
        projects = []

        try:
            keyword_slug = keyword.lower().replace(" ", "-")
            search_url = url_template.format(
                keyword=keyword.replace(" ", "+"),
                keyword_slug=keyword_slug,
            )
            search_url += search_cfg.get("sort_by_date", "")

            await self.page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
            await self.human.think("long")
            await self.human.close_popup(self.platform["login"].get("popup_close", []))

            # Wait for cards
            card_sel = search_cfg.get("job_card_selector", "")
            if card_sel:
                try:
                    await self.page.wait_for_selector(card_sel, timeout=15000)
                except Exception:
                    await self.human.scroll_and_read(total_scrolls=2)

            await self.human.scroll_and_read(total_scrolls=3, read_time_range=(1.0, 2.5))

            cards = await self.page.query_selector_all(card_sel) if card_sel else []
            print(f"   📋 Found {len(cards)} project listings")

            for card in cards[:10]:
                try:
                    info = await self._extract_project_info(card, search_cfg)
                    if info and info.get("title"):
                        projects.append(info)
                except Exception:
                    continue

        except Exception as e:
            print(f"   ❌ Search error: {e}")

        print(f"   ✅ Extracted {len(projects)} valid projects")
        return projects

    async def _extract_project_info(self, card, search_cfg: dict) -> dict:
        """Extract project information from a listing card."""
        info = {}
        base = self.platform["base_url"]

        # Title + URL
        title_sel = search_cfg.get("title_selector", "")
        if title_sel:
            el = await card.query_selector(title_sel)
            if el:
                info["title"] = (await el.inner_text()).strip()
                href = await el.get_attribute("href")
                if href:
                    info["url"] = href if href.startswith("http") else f"{base}{href}"

        if not info.get("title"):
            return {}

        # Description
        desc_sel = search_cfg.get("description_selector", "")
        if desc_sel:
            desc_el = await card.query_selector(desc_sel)
            if desc_el:
                info["description"] = (await desc_el.inner_text()).strip()[:500]

        # Budget
        sal_sel = search_cfg.get("salary_selector", "")
        if sal_sel:
            sal_el = await card.query_selector(sal_sel)
            if sal_el:
                info["budget"] = (await sal_el.inner_text()).strip()

        # Client/Company
        comp_sel = search_cfg.get("company_selector", "")
        if comp_sel:
            comp_el = await card.query_selector(comp_sel)
            if comp_el:
                info["client"] = (await comp_el.inner_text()).strip()

        # Skills
        skill_sel = search_cfg.get("skills_selector", "")
        if skill_sel:
            skill_els = await card.query_selector_all(skill_sel)
            if skill_els:
                info["skills"] = [(await s.inner_text()).strip() for s in skill_els[:8]]

        return info

    # ── Submit Proposal ───────────────────────────────────────────────────

    async def submit_proposal(self, project: dict, dry_run: bool = False) -> bool:
        """Navigate to project and submit a proposal/bid."""
        title = project.get("title", "Unknown")
        url = project.get("url", "")
        apply_cfg = self.platform.get("apply", {})

        print(f"\n📝 {'[DRY RUN] ' if dry_run else ''}Proposing: {title[:50]}...")
        print(f"   💰 Budget: {project.get('budget', 'N/A')}")
        print(f"   🔗 {url[:80]}...")

        try:
            await self.page.goto(url, wait_until="domcontentloaded", timeout=25000)
            await self.human.think("long")
            await self.human.close_popup(self.platform["login"].get("popup_close", []))

            # Read the project description
            await self.human.warmup_browse()

            # Get full description for proposal generation
            desc = project.get("description", "")
            if not desc:
                try:
                    page_text = await self.page.locator("body").inner_text()
                    desc = page_text[:2000]
                except Exception:
                    desc = title

            # Extract contacts
            try:
                page_text = await self.page.locator("body").inner_text()
                contacts = contact_extractor.extract_from_text(page_text)
                if contacts["emails"] or contacts["phones"]:
                    contact_extractor.save_contact(
                        contacts, job_title=title,
                        company=project.get("client", ""),
                        url=url, platform=self.platform_name,
                    )
            except Exception:
                pass

            # Find Apply/Bid button
            apply_btn = None
            for sel in apply_cfg.get("apply_button", []):
                try:
                    btn = self.page.locator(sel).first
                    if await btn.is_visible(timeout=3000):
                        apply_btn = btn
                        break
                except Exception:
                    continue

            if not apply_btn:
                print(f"   ⚠️ No Apply/Bid button found. Skipping.")
                return False

            if dry_run:
                print(f"   🏷️ [DRY RUN] Would submit proposal here.")
                return True

            await self.human.click_element(apply_btn)
            await self.human.think("long")

            # Generate personalized proposal
            proposal = await self._generate_proposal(title, desc, project.get("skills", []))
            print(f"   📝 Proposal generated ({len(proposal)} chars)")

            # Fill proposal field
            proposal_sel = apply_cfg.get("proposal_field", "")
            if proposal_sel:
                try:
                    field = self.page.locator(proposal_sel).first
                    if await field.is_visible(timeout=5000):
                        await field.click()
                        await self.page.keyboard.press("Control+a")
                        await self.page.keyboard.press("Backspace")
                        # Type with human-like speed
                        for char in proposal:
                            await self.page.keyboard.type(char)
                            await asyncio.sleep(random.uniform(0.01, 0.03))
                        await self.human.think("quick")
                except Exception as e:
                    print(f"   ⚠️ Could not fill proposal: {e}")

            # Fill bid amount
            bid_sel = apply_cfg.get("bid_field", "")
            if bid_sel:
                try:
                    bid_field = self.page.locator(bid_sel).first
                    if await bid_field.is_visible(timeout=3000):
                        bid_amount = self._calculate_bid(project)
                        await bid_field.click()
                        await self.page.keyboard.press("Control+a")
                        await self.page.keyboard.press("Backspace")
                        await bid_field.fill(str(bid_amount))
                        print(f"   💰 Bid amount: ${bid_amount}")
                except Exception:
                    pass

            # Submit
            submit_sel = apply_cfg.get("submit_proposal", "")
            if submit_sel:
                try:
                    submit_btn = self.page.locator(submit_sel).first
                    if await submit_btn.is_visible(timeout=5000):
                        await self.human.click_element(submit_btn)
                        await self.human.think("long")
                except Exception:
                    pass

            # Check success
            for sel in apply_cfg.get("success_indicators", []):
                try:
                    if await self.page.locator(sel).first.is_visible(timeout=5000):
                        print(f"   ✅ Proposal submitted for {title[:40]}!")
                        job_filter.mark_applied(
                            url=url, title=title,
                            company=project.get("client", ""),
                            platform=self.platform_name,
                            salary_text=project.get("budget", ""),
                        )
                        return True
                except Exception:
                    continue

            print(f"   ✅ Proposal submitted (assumed success)")
            return True

        except Exception as e:
            print(f"   ❌ Proposal error: {e}")
            return False

    async def _generate_proposal(self, title: str, description: str, skills: list) -> str:
        """Generate a personalized freelance proposal using AI."""
        skills_str = ", ".join(skills[:10]) if skills else "web development, Python, React"

        prompt = (
            f"Write a winning freelance proposal for this project:\n"
            f"Title: {title}\n"
            f"Description: {description[:800]}\n"
            f"Required Skills: {skills_str}\n\n"
            f"Freelancer Profile:\n"
            f"Name: {config.seeker_name}\n"
            f"Experience: {config.experience_years} years\n"
            f"Key Skills: {', '.join(config.skills[:15])}\n\n"
            f"Write a persuasive, professional proposal (150-250 words). "
            f"Address the client's needs, mention relevant experience, "
            f"and propose a clear approach. Be specific, not generic. "
            f"Start with greeting, end with call to action. No markdown."
        )

        try:
            proposal = await ai_brain.answer_question(prompt, job_context=title)
            if proposal and len(proposal) > 50:
                return proposal
        except Exception:
            pass

        # Fallback deterministic proposal
        return (
            f"Hi,\n\n"
            f"I'm {config.seeker_name}, a software developer with {config.experience_years} years "
            f"of experience in {', '.join(config.skills[:5])}. "
            f"I've read your project requirements for '{title}' carefully and I'm confident "
            f"I can deliver high-quality work.\n\n"
            f"My relevant skills include {skills_str}, and I have experience building "
            f"similar solutions. I follow clean code practices, write comprehensive tests, "
            f"and maintain clear communication throughout the project.\n\n"
            f"I'd love to discuss your project in more detail. I'm available to start "
            f"immediately and can deliver within the proposed timeline.\n\n"
            f"Looking forward to hearing from you!\n"
            f"Best regards,\n{config.seeker_name}"
        )

    def _calculate_bid(self, project: dict) -> int:
        """Calculate appropriate bid amount based on project details."""
        freelance_cfg = self.platform.get("freelance", {})
        budget_text = project.get("budget", "")

        # Try to parse budget from text
        import re
        numbers = re.findall(r'[\d,]+', budget_text.replace(',', ''))
        if numbers:
            amounts = [int(n) for n in numbers if n.isdigit()]
            if len(amounts) >= 2:
                # Budget range: bid at ~80% of max
                return int(amounts[1] * 0.8)
            elif amounts:
                return int(amounts[0] * 0.85)

        # Default bid
        return freelance_cfg.get("bid_amount_usd", 200)

    # ── Main Runner ───────────────────────────────────────────────────────

    async def run(
        self,
        keywords: list[str] = None,
        max_proposals: int = None,
        headless: bool = False,
        dry_run: bool = False,
    ) -> dict:
        """Run full freelance proposal flow."""
        freelance_cfg = self.platform.get("freelance", {})
        max_proposals = max_proposals or min(config.max_applies_per_session, 5)

        if not keywords:
            project_types = freelance_cfg.get("project_types", [])
            if project_types:
                shuffle(project_types)
                keywords = project_types[:5]
            else:
                all_titles = list(config.job_titles[:10])
                shuffle(all_titles)
                keywords = all_titles[:5]

        print("=" * 60)
        print(f"  🤖 OmniAgent — {self.name} Proposal Bot ({'DRY RUN' if dry_run else 'LIVE'})")
        print(f"  📊 Max proposals: {max_proposals}")
        print(f"  🎯 Categories: {', '.join(keywords[:4])}...")
        print("=" * 60)

        job_filter.reset_session()
        total_submitted = 0
        total_skipped = 0
        self.visited_urls = set()

        pw, _, context, page = await create_stealth_browser(
            self.platform_name, headless=headless
        )
        self.page = page
        self.human = HumanSimulator(page)

        try:
            if not await self.login():
                return {"platform": self.platform_name, "submitted": 0, "skipped": 0}

            await self.human.warmup_browse()

            for keyword in keywords:
                if total_submitted >= max_proposals:
                    print(f"\n🎯 Reached max proposals ({max_proposals}).")
                    break

                projects = await self.search_projects(keyword)

                for project in projects:
                    if total_submitted >= max_proposals:
                        break

                    url = project.get("url", "")
                    url_key = url.split("?")[0].lower()
                    if url_key in self.visited_urls:
                        continue
                    self.visited_urls.add(url_key)

                    success = await self.submit_proposal(project, dry_run=dry_run)
                    if success:
                        total_submitted += 1
                    else:
                        total_skipped += 1

                    if total_submitted < max_proposals:
                        await self.human.between_jobs()

        except Exception as e:
            print(f"\n❌ {self.name} bot error: {e}")

        finally:
            await context.close()
            await pw.stop()

        print(f"\n{'=' * 60}")
        print(f"  📊 {self.name} Proposal Summary")
        print(f"  ✅ Submitted: {total_submitted}")
        print(f"  ⏭️ Skipped: {total_skipped}")
        print(f"{'=' * 60}")

        return {
            "platform": self.platform_name,
            "submitted": total_submitted,
            "skipped": total_skipped,
        }


# ── CLI ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="OmniAgent Freelance Proposal Bot")
    parser.add_argument("platform", help="Platform (upwork, freelancer, fiverr, flexjobs)")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--keywords", type=str, help="Comma-separated project types")
    parser.add_argument("--max", type=int, default=3)
    args = parser.parse_args()

    kw = [k.strip() for k in args.keywords.split(",")] if args.keywords else None

    try:
        engine = FreelanceApplyEngine(args.platform)
        asyncio.run(engine.run(
            keywords=kw,
            max_proposals=args.max,
            headless=args.headless,
            dry_run=args.dry_run,
        ))
    except KeyboardInterrupt:
        print("\n👋 Bot stopped by user.")
