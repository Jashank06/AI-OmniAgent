"""
setup_7day_marketing.py
───────────────────────
Schedules 14 marketing posts (2x daily for 7 days) using the OmniAgent scheduler.
Each post uses the 'marketing_run_daily_post' tool.

Run:
    python3 setup_7day_marketing.py
"""

import asyncio
import httpx
from datetime import datetime, timedelta

# API endpoint
API_URL = "http://localhost:8000/schedule"

# Campaign configuration
FOCUS_AREAS = [
    "General Awareness & AI Content",
    "Overcoming Gmail Sender Limits",
    "Real-time Open & Click Analytics",
    "Engaging Polls & Forms in Emails",
    "Secure SMTP Smart Transporter",
    "Visual HTML Editor & Merchant Tags",
    "Scaling Freelance & SaaS Business"
]

async def main():
    print("=" * 60)
    print("  OmniAgent — 7-Day Marketing Campaign Setup (Direct API)")
    print("=" * 60)
    
    base_time = datetime.utcnow()
    # Start tomorrow at 10:00 AM UTC
    start_date = (base_time + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        for day in range(7):
            focus = FOCUS_AREAS[day]
            day_num = day + 1
            
            # Times: 10:00 AM and 06:00 PM (18:00) UTC
            slots = [10, 18]
            
            for hour in slots:
                run_at = start_date + timedelta(days=day, hours=hour)
                run_at_str = run_at.isoformat() + "Z"
                
                print(f"📅 Scheduling Day {day_num} [{focus}] at {run_at_str}")
                
                # Direct payload for the /schedule endpoint
                payload = {
                    "tool_name": "marketing_run_daily_post",
                    "run_at": run_at_str,
                    "args": {
                        "day_number": day_num,
                        "focus_area": focus
                    }
                }
                
                try:
                    resp = await client.post(API_URL, json=payload, timeout=30)
                    if resp.is_success:
                        data = resp.json()
                        print(f"   ✅ Scheduled: ID {data.get('task_id')} | {data.get('message')}")
                    else:
                        print(f"   ❌ Failed: {resp.status_code} - {resp.text}")
                except Exception as e:
                    print(f"   ❌ Error: {e}")
                
    print("\n" + "=" * 60)
    print(f"Total 14 posts scheduled for the next 7 days.")
    print("Make sure the OmniAgent server is running!")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(main())
