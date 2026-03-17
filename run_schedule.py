import asyncio
import httpx
import json
from datetime import datetime, timedelta

async def main():
    with open("log_script.txt", "w") as f:
        f.write("Starting script...\n")
        posts = [
            "🚀 Boost your email outreach with AI-Powered features! Download Email Sender Pro: https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "Stop sending bulk emails manually! 📈 Automation is here: https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "📊 Track opens, clicks, and locations with interactive maps. Get Email Sender Pro: https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "Analytics that give you the edge! 🌍 Discover more: https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "⏰ Set & Forget recurring campaigns! Daily, weekly, or monthly emails made easy. https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "Scale your SaaS/Freelancing business today! 🕒 https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "📄 Sync Google Sheets contacts directly into your campaigns! Faster outreach: https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "Native column mapping for perfect merge tags! 📎 https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "✨ Native HTML Editor with merge tags. Build beautiful emails in seconds. https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "Stunning glassmorphism UI for a premium experience! 🎨 https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "🗳️ Engage with Polls & Forms! Collect valuable data right in-app. https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "Data-driven marketing made simple! 🗳️📈 https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "🛡️ Smart SMTP Transporter avoids restrictions for better inbox delivery. https://play.google.com/store/apps/details?id=com.emailsenderpro.app",
            "Reliable bulk email for the mobile-first era! 🛡️📬 https://play.google.com/store/apps/details?id=com.emailsenderpro.app"
        ]
        
        base_time = datetime.now()
        async with httpx.AsyncClient(timeout=30.0) as client:
            for i, text in enumerate(posts):
                day = i // 2
                hour = 10 if i % 2 == 0 else 18
                run_at = (base_time + timedelta(days=day+1)).replace(hour=hour, minute=0, second=0, microsecond=0)
                
                payload = {
                    "command": f"Schedule broadcast to @emailgrowth_lab at {run_at.isoformat()} with text: {text}"
                }
                
                try:
                    resp = await client.post("http://localhost:8000/command", json=payload)
                    f.write(f"Post {i+1} status: {resp.status_code}\n")
                except Exception as e:
                    f.write(f"Post {i+1} failed: {e}\n")
        f.write("Finished.\n")

if __name__ == "__main__":
    asyncio.run(main())
