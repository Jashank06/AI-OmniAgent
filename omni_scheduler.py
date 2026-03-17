"""
omni_scheduler.py
─────────────────
OmniAgent Unified Promotion Scheduler.

Runs as a daemon that triggers omni_poster at optimal times for each platform.
Uses APScheduler for cron-like scheduling with IST timezone support.

Usage:
  python omni_scheduler.py           # Start the scheduler daemon
  python omni_scheduler.py --once    # Run one cycle immediately and exit

Schedule (IST):
  ┌─────────────────────┬───────────┬─────────────────────────────────┐
  │ Platform            │ Frequency │ Timing (IST)                    │
  ├─────────────────────┼───────────┼─────────────────────────────────┤
  │ Facebook            │ 2x/day    │ 10:00 AM, 7:00 PM              │
  │ Instagram           │ 1x/day    │ 12:00 PM                       │
  │ Telegram            │ 2x/day    │ 9:00 AM, 6:00 PM               │
  # │ Pinterest           │ 1x/day    │ 11:00 AM (DISABLED)           │
  │ Slack               │ 1x/day    │ 10:30 AM                       │
  │ Dev.to              │ MWF       │ 8:00 AM                        │
  │ Hashnode            │ Tu/Th     │ 8:00 AM                        │
  │ Hacker News         │ Wed       │ 9:00 PM                        │
  │ Quora               │ 2x/day    │ 11:00 AM, 4:00 PM              │
  # │ Indie Hackers       │ Friday    │ 3:00 PM (DISABLED)            │
  └─────────────────────┴───────────┴─────────────────────────────────┘
"""

import asyncio
import argparse
import logging
import os
import sys
import signal

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from tools.omni_poster import run_omni_poster, get_active_platforms
from tools.job_bot_orchestrator import run_job_bot

log = logging.getLogger(__name__)

# ── IST Timezone ──────────────────────────────────────────────────────────────
IST = "Asia/Kolkata"


# ── Wrapper Functions (APScheduler needs sync-compatible callables) ───────────

async def _post_job(platforms: list[str], focus: str = ""):
    """Wrapper that calls the poster for specific platforms."""
    try:
        log.info("🕐 Scheduled job firing for: %s", ", ".join(platforms))
        await run_omni_poster(platforms=platforms, focus_area=focus)
    except Exception as exc:
        log.error("Scheduled job failed for %s: %s", platforms, exc)


def _make_job(platforms: list[str], focus: str = ""):
    """Create an async job for APScheduler."""
    async def job():
        await _post_job(platforms, focus)
    return job


# ── Schedule Setup ────────────────────────────────────────────────────────────

def setup_scheduler(scheduler: AsyncIOScheduler, active: list[str]):
    """Register all cron jobs for active platforms."""

    print(f"\n📅 Setting up schedule for {len(active)} active platforms...\n")

    # ── Facebook (2x/day) ────────────────────────────────────────────
    if "facebook" in active:
        scheduler.add_job(_make_job(["facebook"]), CronTrigger(hour=10, minute=0, timezone=IST),
                          id="fb_am", name="Facebook AM", replace_existing=True)
        scheduler.add_job(_make_job(["facebook"]), CronTrigger(hour=19, minute=0, timezone=IST),
                          id="fb_pm", name="Facebook PM", replace_existing=True)
        print("  ✅ Facebook: 10:00 AM, 7:00 PM IST")

    # ── Instagram (1x/day) ───────────────────────────────────────────
    if "instagram" in active:
        scheduler.add_job(_make_job(["instagram"]), CronTrigger(hour=12, minute=0, timezone=IST),
                          id="ig_noon", name="Instagram Noon", replace_existing=True)
        print("  ✅ Instagram: 12:00 PM IST")

    # ── Telegram (2x/day) ────────────────────────────────────────────
    if "telegram" in active:
        scheduler.add_job(_make_job(["telegram"]), CronTrigger(hour=9, minute=0, timezone=IST),
                          id="tg_am", name="Telegram AM", replace_existing=True)
        scheduler.add_job(_make_job(["telegram"]), CronTrigger(hour=18, minute=0, timezone=IST),
                          id="tg_pm", name="Telegram PM", replace_existing=True)
        print("  ✅ Telegram: 9:00 AM, 6:00 PM IST")

    # ── Pinterest (Disabled) ───────────────────────────────────────────
    # if "pinterest" in active:
    #     scheduler.add_job(_make_job(["pinterest"]), CronTrigger(hour=11, minute=0, timezone=IST),
    #                       id="pin_am", name="Pinterest AM", replace_existing=True)
    #     print("  ✅ Pinterest: 11:00 AM IST")

    # ── Slack (1x/day) ───────────────────────────────────────────────
    if "slack" in active:
        scheduler.add_job(_make_job(["slack"]), CronTrigger(hour=10, minute=30, timezone=IST),
                          id="slack_am", name="Slack AM", replace_existing=True)
        print("  ✅ Slack: 10:30 AM IST")

    # ── Twitter (2x/day) ─────────────────────────────────────────────
    if "twitter" in active:
        scheduler.add_job(_make_job(["twitter"]), CronTrigger(hour=10, minute=15, timezone=IST),
                          id="tw_am", name="Twitter AM", replace_existing=True)
        scheduler.add_job(_make_job(["twitter"]), CronTrigger(hour=19, minute=30, timezone=IST),
                          id="tw_pm", name="Twitter PM", replace_existing=True)
        print("  ✅ Twitter: 10:15 AM, 7:30 PM IST")

    # ── LinkedIn (1x/day) ────────────────────────────────────────────
    if "linkedin" in active:
        scheduler.add_job(_make_job(["linkedin"]), CronTrigger(hour=9, minute=30, timezone=IST),
                          id="li_am", name="LinkedIn AM", replace_existing=True)
        print("  ✅ LinkedIn: 9:30 AM IST")

    # ── Dev.to (Mon/Wed/Fri) ─────────────────────────────────────────
    if "devto" in active:
        scheduler.add_job(_make_job(["devto"]), CronTrigger(day_of_week="mon,wed,fri", hour=8, minute=0, timezone=IST),
                          id="devto_mwf", name="Dev.to MWF", replace_existing=True)
        print("  ✅ Dev.to: 8:00 AM IST (Mon/Wed/Fri)")

    # ── Hashnode (Tue/Thu) ───────────────────────────────────────────
    if "hashnode" in active:
        scheduler.add_job(_make_job(["hashnode"]), CronTrigger(day_of_week="tue,thu", hour=8, minute=0, timezone=IST),
                          id="hashnode_tuth", name="Hashnode Tu/Th", replace_existing=True)
        print("  ✅ Hashnode: 8:00 AM IST (Tue/Thu)")

    # ── Hacker News (Wednesday) ──────────────────────────────────────
    if "hackernews" in active:
        scheduler.add_job(_make_job(["hackernews"]), CronTrigger(day_of_week="wed", hour=21, minute=0, timezone=IST),
                          id="hn_wed", name="Hacker News Wed", replace_existing=True)
        print("  ✅ Hacker News: 9:00 PM IST (Wed)")

    # ── Quora (2x/day) ───────────────────────────────────────────────
    if "quora" in active:
        scheduler.add_job(_make_job(["quora"]), CronTrigger(hour=11, minute=0, timezone=IST),
                          id="quora_am", name="Quora AM", replace_existing=True)
        scheduler.add_job(_make_job(["quora"]), CronTrigger(hour=16, minute=0, timezone=IST),
                          id="quora_pm", name="Quora PM", replace_existing=True)
        print("  ✅ Quora: 11:00 AM, 4:00 PM IST")

    # ── Indie Hackers (Disabled) ───────────────────────────────────────
    # if "indiehackers" in active:
    #     scheduler.add_job(_make_job(["indiehackers"]), CronTrigger(day_of_week="fri", hour=15, minute=0, timezone=IST),
    #                       id="ih_fri", name="Indie Hackers Fri", replace_existing=True)
    #     print("  ✅ Indie Hackers: 3:00 PM IST (Fri)")

    # ── Job Application Bot ──────────────────────────────────────────
    # Naukri (2x/day) — applies at peak hours when real users apply
    async def _job_bot_naukri():
        try:
            await run_job_bot(platforms=["naukri"], headless=True)
        except Exception as e:
            log.error("Job bot (Naukri) failed: %s", e)

    async def _job_bot_internshala():
        try:
            await run_job_bot(platforms=["internshala"], headless=True)
        except Exception as e:
            log.error("Job bot (Internshala) failed: %s", e)

    scheduler.add_job(_job_bot_naukri, CronTrigger(hour=10, minute=30, timezone=IST),
                      id="job_naukri_am", name="Naukri Job Apply AM", replace_existing=True)
    scheduler.add_job(_job_bot_naukri, CronTrigger(hour=15, minute=30, timezone=IST),
                      id="job_naukri_pm", name="Naukri Job Apply PM", replace_existing=True)
    scheduler.add_job(_job_bot_internshala, CronTrigger(hour=14, minute=0, timezone=IST),
                      id="job_internshala", name="Internshala Apply", replace_existing=True)
    print("  ✅ Naukri Jobs: 10:30 AM, 3:30 PM IST")
    print("  ✅ Internshala: 2:00 PM IST")

    total_jobs = len(scheduler.get_jobs())
    print(f"\n📊 Total scheduled jobs: {total_jobs}")


# ── Main ──────────────────────────────────────────────────────────────────────

async def main(once: bool = False):
    """Start the scheduler daemon or run once."""
    active = get_active_platforms()

    print(f"\n{'═'*60}")
    print(f"  🤖 OmniAgent Promotion Scheduler")
    print(f"  📋 Active platforms: {', '.join(active) if active else 'NONE'}")
    print(f"{'═'*60}")

    if not active:
        print("\n❌ No active platforms found. Please set credentials in .env")
        return

    if once:
        print("\n🔄 Running one-time posting cycle...")
        await run_omni_poster()
        return

    # Set up the APScheduler
    scheduler = AsyncIOScheduler()
    setup_scheduler(scheduler, active)
    scheduler.start()

    print(f"\n🟢 Scheduler is RUNNING. Press Ctrl+C to stop.\n")

    # Keep the event loop alive
    stop_event = asyncio.Event()

    def _signal_handler(sig, frame):
        print("\n\n👋 Shutting down scheduler...")
        scheduler.shutdown(wait=False)
        stop_event.set()

    signal.signal(signal.SIGINT, _signal_handler)
    signal.signal(signal.SIGTERM, _signal_handler)

    await stop_event.wait()
    print("✅ Scheduler stopped gracefully.")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler("logs/omni_poster.log", mode="a"),
        ],
    )

    # Ensure logs directory exists
    os.makedirs("logs", exist_ok=True)

    parser = argparse.ArgumentParser(description="OmniAgent Promotion Scheduler")
    parser.add_argument("--once", action="store_true", help="Run one cycle and exit")
    args = parser.parse_args()

    asyncio.run(main(once=args.once))
