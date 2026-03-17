import asyncio
import logging
import sys
import os

# Ensure we can import from the project root
sys.path.append(os.getcwd())

from tools.auto_marketing import run_daily_post
from core.config import settings

# Setup logging to see what's happening
logging.basicConfig(level=logging.INFO)

async def test_post():
    print("\n" + "="*60)
    print(" 🧪 TESTING AUTO-MARKETING TOOL (TEXT + IMAGE)")
    print("="*60)
    
    # We'll run a test for "Day 99" with a specific focus
    day = 99
    focus = "Ultimate Bulk Email Automation for Startups"
    
    print(f"📡 Generating content for Day {day}...")
    print(f"🎯 Focus: {focus}\n")
    
    try:
        result = await run_daily_post(day_number=day, focus_area=focus)
        print("\n" + "-"*60)
        print("📝 FINAL RESULT:")
        print(result)
        print("-"*60)
    except Exception as e:
        print(f"\n❌ CRITICAL ERROR: {e}")

if __name__ == "__main__":
    asyncio.run(test_post())
