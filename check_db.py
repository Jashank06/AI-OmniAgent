import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
import os

async def main():
    client = AsyncIOMotorClient("mongodb+srv://jaykumar0305_db_user:vjhv49RnPxXppcXE@cluster0.6d8qxaf.mongodb.net/?appName=Cluster0")
    db = client.omniagent
    count = await db.scheduled_tasks.count_documents({})
    print(f"Total scheduled tasks: {count}")
    
    tasks = await db.scheduled_tasks.find().sort("run_at", 1).to_list(100)
    for t in tasks:
        print(f"Task: {t['tool_name']} at {t['run_at']} | Args: {t['args']}")

if __name__ == "__main__":
    asyncio.run(main())
