"""
schedule_outreach_bots.py
─────────────────────────
Consolidated OmniAgent Scheduler for all marketing outreach:
- Quora (5x daily)
- Hacker News / Indie Hackers (5x daily)
- Blog Suite: Medium, Dev.to, Hashnode, Substack, LinkedIn, Ghost (1x daily)

Spreads activity across the day to maintain a human-like profile.
Logs all activity to output/outreach_schedule.log
"""

import asyncio
import logging
import sys
import os
import random
from datetime import datetime, timedelta

# Add parent dir to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '.')))

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from tools.quora_bot import run_quora_bot
from tools.hn_poster import run_hn_poster, SHOW_HN_TITLE_OPTIONS
from tools.blog_poster import run_blog_poster

# ── Logging Setup ─────────────────────────────────────────────────────────────
os.makedirs("output", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("output/outreach_schedule.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
log = logging.getLogger(__name__)

# ── Configurations ────────────────────────────────────────────────────────────
QUORA_SCHEDULE = [(9, 0), (11, 30), (14, 0), (16, 30), (19, 0)]
HN_SCHEDULE    = [(10, 0), (12, 30), (15, 0), (17, 30), (20, 0)]
BLOG_SCHEDULE  = [(13, 0)] # Daily technical blog at 1 PM

QUORA_KEYWORDS = [
    ["how to send bulk emails without getting blocked"],
    ["best bulk email sender android app"],
    ["email marketing app for android free"],
]

def get_wait_time(hour: int, minute: int):
    now = datetime.now()
    target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return (target - now).total_seconds(), target

async def run_quora_job(index: int):
    kw = QUORA_KEYWORDS[index % len(QUORA_KEYWORDS)]
    log.info(f"🤖 [QUORA] Starting run #{index+1} with keyword: {kw[0]}")
    try:
        await run_quora_bot(keywords=kw, max_per_keyword=1, headless=True)
        log.info(f"✅ [QUORA] Run #{index+1} success!")
    except Exception as e:
        log.error(f"❌ [QUORA] Run #{index+1} failed: {e}")

async def run_hn_job(index: int):
    log.info(f"🌐 [HN/IH] Starting run #{index+1}")
    try:
        await run_hn_poster(platform="both", headless=True)
        log.info(f"✅ [HN/IH] Run #{index+1} success!")
    except Exception as e:
        log.error(f"❌ [HN/IH] Run #{index+1} failed: {e}")

async def run_blog_job():
    log.info("📝 [BLOG] Starting daily cross-post...")
    # Generate a sample title/body or tie into the AI generator
    title = random.choice(SHOW_HN_TITLE_OPTIONS).replace("Show HN: ", "")
    body = "Email Sender Pro is the result of months of coding to solve a personal pain point: sending beautiful bulk emails from a phone without complex SMTP setups. Built on Android with local AI for copy generation..."
    try:
        await run_blog_poster(platform="all", title=title, body=body, headless=True)
        log.info("✅ [BLOG] Daily cross-post success!")
    except Exception as e:
        log.error(f"❌ [BLOG] Daily cross-post failed: {e}")

async def main():
    log.info("=" * 60)
    log.info("  OmniAgent — Consolidated Outreach Scheduler")
    log.info("=" * 60)

    q_idx = 0
    hn_idx = 0

    while True:
        now = datetime.now()
        waits = []
        
        # Collect all upcoming slots
        for h, m in QUORA_SCHEDULE:
            w, t = get_wait_time(h, m)
            waits.append((w, t, "quora"))
        for h, m in HN_SCHEDULE:
            w, t = get_wait_time(h, m)
            waits.append((w, t, "hn"))
        for h, m in BLOG_SCHEDULE:
            w, t = get_wait_time(h, m)
            waits.append((w, t, "blog"))

        waits.sort(key=lambda x: x[0])
        wait_secs, target, job_type = waits[0]

        log.info(f"⏰ Next job: [{job_type.upper()}] at {target.strftime('%I:%M %p')} — waiting {wait_secs/60:.1f} mins")
        await asyncio.sleep(wait_secs)

        if job_type == "quora":
            await run_quora_job(q_idx)
            q_idx += 1
        elif job_type == "hn":
            await run_hn_job(hn_idx)
            hn_idx += 1
        elif job_type == "blog":
            await run_blog_job()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("👋 Scheduler stopped by user.")
