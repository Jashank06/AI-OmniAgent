import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from datetime import datetime, timedelta
import os

async def main():
    client = AsyncIOMotorClient("mongodb+srv://jaykumar0305_db_user:vjhv49RnPxXppcXE@cluster0.6d8qxaf.mongodb.net/?appName=Cluster0")
    db = client.omniagent
    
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
    
    # Delete existing scheduled marketing posts to avoid duplicates if any
    await db.scheduled_tasks.delete_many({"tool_name": "telegram_broadcast_omni"})
    
    base_time = datetime.now()
    scheduled_docs = []
    
    for i, text in enumerate(posts):
        day = i // 2
        hour = 10 if i % 2 == 0 else 18
        run_at = (base_time + timedelta(days=day+1)).replace(hour=hour, minute=0, second=0, microsecond=0)
        
        doc = {
            "tool_name": "telegram_broadcast_omni",
            "args": {
                "text": text,
                "channel_id": "@emailgrowth_lab"
            },
            "run_at": run_at,
            "status": "pending",
            "created_at": datetime.utcnow()
        }
        scheduled_docs.append(doc)
    
    if scheduled_docs:
        result = await db.scheduled_tasks.insert_many(scheduled_docs)
        print(f"Successfully inserted {len(result.inserted_ids)} tasks into MongoDB.")

if __name__ == "__main__":
    asyncio.run(main())
