"""
job_bot_orchestrator.py
───────────────────────
OmniAgent Unified Job Bot Orchestrator.
Routes platforms to the correct engine (Naukri/Internshala custom bots,
Universal engine for Tier 1/2, Freelance engine for Tier 3).

Usage:
    python tools/job_bot_orchestrator.py                          # All platforms
    python tools/job_bot_orchestrator.py --platform naukri        # Single platform
    python tools/job_bot_orchestrator.py --tier 1                 # All Tier 1
    python tools/job_bot_orchestrator.py --platform upwork --max 3  # Freelance
    python tools/job_bot_orchestrator.py --dry-run                # Preview mode
    python tools/job_bot_orchestrator.py --list                   # List all platforms
"""

import argparse
import asyncio
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from tools.job_bot_config import config
from tools.platform_registry import (
    get_platform, get_all_platforms, get_platforms_by_tier,
    get_job_portal_platforms, get_freelance_platforms,
    list_all_platform_names, TYPE_FREELANCE, TYPE_PROFILE_ONLY,
)
from tools.contact_extractor import contact_extractor
from tools.adaptive_memory import memory_bank


# ── Platform Routing ──────────────────────────────────────────────────────────

# Custom bots (hand-tuned for best performance)
CUSTOM_BOTS = {"naukri", "internshala"}

# These use the Universal Apply Engine
UNIVERSAL_PLATFORMS = {
    "timesjobs", "shine", "placementindia", "ncs",
    "glassdoor", "instahyre", "hirist", "cutshort", "dice",
    "turing",
}

# These use the Freelance Apply Engine
FREELANCE_PLATFORMS = {"upwork", "flexjobs", "toptal"}


async def run_platform(
    platform_name: str,
    keywords: list = None,
    max_applies: int = None,
    headless: bool = False,
    dry_run: bool = False,
) -> dict:
    """Route a platform to the correct engine and run."""
    name = platform_name.lower()
    result = {"platform": name, "applied": 0, "skipped": 0}

    try:
        if name == "naukri":
            from tools.naukri_bot import run_naukri_bot
            return await run_naukri_bot(
                keywords=keywords, max_applies=max_applies,
                headless=headless, dry_run=dry_run,
            ) or result

        elif name == "internshala":
            from tools.internshala_bot import run_internshala_bot
            return await run_internshala_bot(
                keywords=keywords, max_applies=max_applies,
                headless=headless, dry_run=dry_run,
            ) or result

        elif name in FREELANCE_PLATFORMS:
            from tools.freelance_apply_engine import FreelanceApplyEngine
            engine = FreelanceApplyEngine(name)
            return await engine.run(
                keywords=keywords, max_proposals=max_applies or 3,
                headless=headless, dry_run=dry_run,
            )

        elif name in UNIVERSAL_PLATFORMS:
            from tools.universal_apply_engine import UniversalApplyEngine
            engine = UniversalApplyEngine(name)
            return await engine.run(
                keywords=keywords, max_applies=max_applies,
                headless=headless, dry_run=dry_run,
            )

        else:
            # Try universal engine as fallback
            pcfg = get_platform(name)
            if pcfg:
                from tools.universal_apply_engine import UniversalApplyEngine
                engine = UniversalApplyEngine(name)
                return await engine.run(
                    keywords=keywords, max_applies=max_applies,
                    headless=headless, dry_run=dry_run,
                )
            else:
                print(f"❌ Unknown platform: {name}")
                return result

    except Exception as e:
        print(f"❌ {name} error: {e}")
        return result


# ── Telegram Summary ──────────────────────────────────────────────────────────

async def send_telegram_summary(results: list[dict]):
    """Send session summary via Telegram."""
    if not config.telegram_bot_token or not config.telegram_chat_id:
        return

    total_applied = sum(r.get("applied", 0) + r.get("submitted", 0) for r in results)
    total_skipped = sum(r.get("skipped", 0) for r in results)

    message = (
        f"🤖 *OmniAgent Job Bot Summary*\n"
        f"📅 {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n"
    )

    for r in results:
        name = r.get("platform", "?").title()
        applied = r.get("applied", 0) + r.get("submitted", 0)
        skipped = r.get("skipped", 0)
        emoji = "🟢" if applied > 0 else "🔴"
        message += f"{emoji} {name}: {applied} applied, {skipped} skipped\n"

    message += f"\n📊 *Total: {total_applied} applied, {total_skipped} skipped*"
    message += f"\n📅 Daily limit: {config.max_applies_per_day}"

    # Contact discovery info
    all_contacts = contact_extractor.get_all_contacts()
    today_str = datetime.now().strftime("%Y-%m-%d")
    today_contacts = [
        c for c in all_contacts
        if c.get("found_at", "").startswith(today_str)
    ]
    if today_contacts:
        total_emails = sum(len(c.get("emails", [])) for c in today_contacts)
        total_phones = sum(len(c.get("phones", [])) for c in today_contacts)
        message += f"\n\n🔥 *DISCOVERED CONTACTS:*\n"
        message += f"📧 {total_emails} Emails | 📱 {total_phones} Phone Numbers\n"
        
        # Group by company
        discovery_lines = []
        for tc in today_contacts[-10:]:
            company = tc.get("company", "Unknown")
            role = tc.get("job_title", "Unknown Role")
            emails = tc.get("emails", [])
            phones = tc.get("phones", [])
            contact_str = ""
            if emails:
                contact_str += f"📧 {', '.join(emails)} "
            if phones:
                contact_str += f"📱 {', '.join(phones)}"
            
            if contact_str:
                discovery_lines.append(f"• *{role}* @ *{company}*: {contact_str}")
        
        if discovery_lines:
            message += "\n".join(discovery_lines)

    try:
        import httpx
        url = f"https://api.telegram.org/bot{config.telegram_bot_token}/sendMessage"
        async with httpx.AsyncClient() as client:
            await client.post(url, json={
                "chat_id": config.telegram_chat_id,
                "text": message,
                "parse_mode": "Markdown",
            })
        print("📱 Telegram summary sent!")
    except Exception as e:
        print(f"⚠️ Telegram error: {e}")


# ── Main Orchestrator ─────────────────────────────────────────────────────────

async def run_job_bot(
    platforms: list = None,
    keywords: list = None,
    max_applies: int = None,
    headless: bool = False,
    dry_run: bool = False,
    tier: int = None,
    skip_platforms: list = None,
):
    """Main orchestrator — runs all specified platforms."""
    # Determine which platforms to run
    if tier is not None:
        platforms = get_platforms_by_tier(tier)
    elif not platforms:
        # Default: run configured platforms that have credentials
        platforms = []
        for name in list_all_platform_names():
            pcfg = get_platform(name)
            if pcfg:
                env_email = pcfg.get("env_email", "")
                env_pwd = pcfg.get("env_password", "")
                email = os.environ.get(env_email, "")
                pwd = os.environ.get(env_pwd, "")
                if email and pwd:
                    platforms.append(name)

        # Always include custom bots if they have credentials
        if config.naukri_email and config.naukri_password:
            if "naukri" not in platforms:
                platforms.insert(0, "naukri")
        if config.internshala_email and config.internshala_password:
            if "internshala" not in platforms:
                platforms.insert(1, "internshala")

    if not platforms:
        print("❌ No platforms configured. Add credentials to .env first.")
        return

    if skip_platforms:
        platforms = [p for p in platforms if p not in skip_platforms]
        if not platforms:
            print("❌ All platforms were skipped.")
            return

    max_applies = max_applies or config.max_applies_per_session

    # Daily limit check
    today_count = config.today_apply_count()
    if today_count >= config.max_applies_per_day:
        print(f"⚠️ Daily limit reached ({today_count}/{config.max_applies_per_day}). Try tomorrow!")
        return

    # Print banner
    platform_names = ", ".join(p.title() for p in platforms[:6])
    if len(platforms) > 6:
        platform_names += f"... (+{len(platforms)-6} more)"

    print("═" * 60)
    print(f"  🤖 OmniAgent — Universal Job Bot")
    print(f"  📋 Platforms: {platform_names}")
    print(f"  📊 Max per platform: {max_applies}")
    print(f"  🕵️ Mode: {'HEADLESS' if headless else 'VISIBLE'}")
    print(f"  {'🏷️ DRY RUN' if dry_run else '🔥 LIVE MODE'}")
    print(f"  📅 Today's applies so far: {today_count}/{config.max_applies_per_day}")
    print("═" * 60)

    results = []
    for platform in platforms:
        if today_count >= config.max_applies_per_day:
            print(f"\n⚠️ Daily limit reached. Stopping.")
            break

        pcfg = get_platform(platform)
        display_name = pcfg.get("name", platform.title()) if pcfg else platform.title()
        
        # Per-platform limit logic: Use platform's specific limit if defined, otherwise fallback
        platform_limit = pcfg.get("daily_limit") if pcfg else None
        if platform_limit is None:
            platform_limit = max_applies or 20

        print(f"\n{'─' * 40}")
        print(f"  🚀 Starting {display_name} (Limit: {platform_limit})...")
        print(f"{'─' * 40}")

        result = await run_platform(
            platform, keywords=keywords,
            max_applies=platform_limit,
            headless=headless, dry_run=dry_run,
        )

        results.append(result)
        today_count += result.get("applied", 0) + result.get("submitted", 0)

    # Send Telegram summary
    if results:
        await send_telegram_summary(results)

    # Print final summary
    total_applied = sum(r.get("applied", 0) + r.get("submitted", 0) for r in results)
    total_skipped = sum(r.get("skipped", 0) for r in results)

    print(f"\n{'═' * 60}")
    print(f"  🎉 OmniAgent — Session Complete!")
    print(f"  📋 Platforms run: {len(results)}")
    print(f"  ✅ Total Applied: {total_applied}")
    print(f"  ⏭️ Total Skipped: {total_skipped}")
    print(f"  📅 Daily total: {today_count}/{config.max_applies_per_day}")
    print(f"{'═' * 60}")


def list_platforms():
    """Print all supported platforms."""
    print("\n🤖 OmniAgent — Supported Platforms\n")
    print(f"{'Platform':<20} {'Type':<15} {'Tier':<6} {'Engine':<12} {'Credentials'}")
    print("─" * 80)

    for name in list_all_platform_names():
        pcfg = get_platform(name)
        env_email = pcfg.get("env_email", "")
        env_pwd = pcfg.get("env_password", "")
        has_creds = "✅" if os.environ.get(env_email) and os.environ.get(env_pwd) else "❌"

        p_type = pcfg.get("type", "?")
        tier = pcfg.get("tier", "?")
        display = pcfg.get("name", name)

        if name in CUSTOM_BOTS:
            engine = "Custom"
        elif name in FREELANCE_PLATFORMS:
            engine = "Freelance"
        else:
            engine = "Universal"

        print(f"{display:<20} {p_type:<15} {tier!s:<6} {engine:<12} {has_creds}")

    # Also show Naukri and Internshala
    naukri_creds = "✅" if config.naukri_email and config.naukri_password else "❌"
    intern_creds = "✅" if config.internshala_email and config.internshala_password else "❌"
    print(f"{'Naukri.com':<20} {'job_portal':<15} {'1':<6} {'Custom':<12} {naukri_creds}")
    print(f"{'Internshala':<20} {'job_portal':<15} {'1':<6} {'Custom':<12} {intern_creds}")

    print(f"\n📊 Total: {len(list_all_platform_names()) + 2} platforms supported")


# ── CLI ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="OmniAgent Universal Job Bot Orchestrator")
    parser.add_argument("--platform", type=str, help="Run specific platform(s), comma-separated")
    parser.add_argument("--tier", type=int, choices=[1, 2, 3], help="Run all platforms in tier")
    parser.add_argument("--headless", action="store_true", help="Run headless")
    parser.add_argument("--dry-run", action="store_true", help="Preview without applying")
    parser.add_argument("--keywords", type=str, help="Comma-separated keywords")
    parser.add_argument("--max", type=int, default=None, help="Max applies per platform")
    parser.add_argument("--list", action="store_true", help="List all supported platforms")
    parser.add_argument("--all", action="store_true", help="Run all platforms with credentials")
    parser.add_argument("--skip", type=str, help="Skip specific platform(s), comma-separated")
    parser.add_argument("--external", action="store_true", default=None, help="Enable external site apply")
    parser.add_argument("--no-external", action="store_true", help="Disable external site apply")
    parser.add_argument("--analytics", action="store_true", help="Show application analytics")
    args = parser.parse_args()

    if args.list:
        list_platforms()
        sys.exit(0)

    if args.analytics:
        stats = memory_bank.get_analytics_summary()
        print("\n📊 OmniAgent — Application Analytics\n")
        print(f"  Total Attempts: {stats['total_attempts']}")
        print(f"  Successes: {stats['total_success']}")
        print(f"  Overall Rate: {stats['overall_rate']}")
        if stats['by_ats']:
            print(f"\n  By ATS Platform:")
            for ats, data in stats['by_ats'].items():
                print(f"    {ats.title():.<20} {data['total']} attempts, {data['success']} success ({data['rate']})")
        sys.exit(0)

    # Handle --external / --no-external flags
    if args.no_external:
        config.allow_external_apply = False
    elif args.external:
        config.allow_external_apply = True

    platforms = None
    if args.platform:
        platforms = [p.strip().lower() for p in args.platform.split(",")]
    elif args.all:
        platforms = None  # Will auto-detect from credentials
        
    skip_platforms = None
    if args.skip:
        skip_platforms = [p.strip().lower() for p in args.skip.split(",")]

    kw = [k.strip() for k in args.keywords.split(",")] if args.keywords else None

    try:
        asyncio.run(run_job_bot(
            platforms=platforms,
            keywords=kw,
            max_applies=args.max,
            headless=args.headless,
            dry_run=args.dry_run,
            tier=args.tier,
            skip_platforms=skip_platforms,
        ))
    except KeyboardInterrupt:
        print("\n👋 Bot stopped by user.")
