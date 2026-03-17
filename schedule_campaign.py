import asyncio
import httpx
import json
from datetime import datetime, timedelta

async def generate_posts():
    prompt = """
    Generate 14 distinct, high-quality Telegram posts for '@emailgrowth_lab' channel to promote 'Email Sender Pro'.
    Play Store: https://play.google.com/store/apps/details?id=com.emailsenderpro.app
    
    Structure: 2 posts per day for 7 days.
    - AM: Educational, highlighting a specific feature (AI, Analytics, Scheduling, Sheets etc).
    - PM: Short, punchy CTA with lots of emojis.
    
    IMPORTANT: You MUST return a JSON list containing 14 strings. No keys, no extra objects.
    Example: ["Post 1 text", "Post 2 text", ..., "Post 14 text"]
    """
    
    url = "http://localhost:11434/api/generate"
    payload = {
        "model": "llama3.2:3b",
        "prompt": prompt,
        "stream": False,
        "format": "json"
    }
    
    async with httpx.AsyncClient(timeout=180.0) as client:
        resp = await client.post(url, json=payload)
        data = resp.json()
        raw_resp = data.get("response", "")
        # Try to parse as list
        try:
            parsed = json.loads(raw_resp)
            if isinstance(parsed, list):
                return parsed
            if isinstance(parsed, dict):
                # Check for a single key that is a list
                for val in parsed.values():
                    if isinstance(val, list) and len(val) >= 7:
                        return val
        except:
            pass
        return None

async def schedule_all():
    posts = await generate_posts()
    if not posts:
        # Fallback hardcoded-ish templates if AI fails to give JSON
        print("AI generation failed or returned bad format. Using fallback structured posts.")
        posts = [
            "🚀 Elevate your email marketing with AI-Powered features in Email Sender Pro! https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "Stop waiting! Start sending! 📈 Get Email Sender Pro now: https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "📊 Deep insights are here! Track opens, clicks, and locations with our interactive analytics map. https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "Analytics that WOW! 🌍 See where your emails land: https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "⏰ Set & Forget! Schedule your monthly newsletters once and let OmniAgent do the rest. https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "Automation at your fingertips! 🕒 Save time with Email Sender Pro: https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "📄 Love Google Sheets? Sync your contacts directly and map custom fields in seconds! https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "Sheets + Sync = Success! 📈 https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "✨ Native HTML Editor is here! Build beautiful emails without leaving the app. https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "Design, Send, Prosper! 🎨✨ https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "🗳️ New Feature: Polls & Forms! Engage your audience and see live data in-app. https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "Engagement level: PRO! 🗳️🚀 Get the update: https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "🛡️ SMTP Smart Transporter: Automatically bypass restrictions for reliable delivery. https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "Inbox delivery, guaranteed! 🛡️📬 Download: https://play.google.com/store/apps/details?id=com.emailsenderpro.app"
        ]

    print(f"Scheduling {len(posts)} posts...")
    base_time = datetime.now()
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        for i, post_text in enumerate(posts[:14]):
            day = i // 2
            # AM at 11:00 AM, PM at 07:00 PM
            target_hour = 11 if i % 2 == 0 else 19
            run_at = (base_time + timedelta(days=day)).replace(hour=target_hour, minute=0, second=0, microsecond=0)
            
            # If generated time is in the past, move to tomorrow
            if run_at < datetime.now():
                run_at += timedelta(days=1)
                
            payload = {
                "action": "schedule_post",
                "args": {
                    "tool_name": "telegram_broadcast_omni",
                    "run_at": run_at.isoformat(),
                    "channel_id": "@emailgrowth_lab",
                    "text": post_text
                }
            }
            
            resp = await client.post("http://localhost:8000/command", json={"command": f"Schedule broadcast to @emailgrowth_lab at {run_at.isoformat()} with text: {post_text}"})
            print(f"Scheduled {i+1}/14: {resp.status_code}")

if __name__ == "__main__":
    asyncio.run(schedule_all())
