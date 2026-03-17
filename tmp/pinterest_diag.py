import asyncio
import httpx
import os
import sys

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.config import settings

async def test_pinterest():
    token = settings.pinterest_access_token
    print(f"Testing Pinterest token: {token[:10]}...")
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    
    async with httpx.AsyncClient() as client:
        # 1. Test token validity
        print("\nChecking user account...")
        resp = await client.get("https://api.pinterest.com/v5/user_account", headers=headers)
        if resp.status_code == 200:
            print(f"✅ Token is VALID. User: {resp.json().get('username')}")
        else:
            print(f"❌ Token is INVALID (401). Error: {resp.text}")
            return

        # 2. Check boards
        print("\nFetching boards...")
        resp = await client.get("https://api.pinterest.com/v5/boards", headers=headers)
        if resp.status_code == 200:
            boards = resp.json().get("items", [])
            print(f"Found {len(boards)} boards:")
            for b in boards:
                print(f" - {b.get('name')} (ID: {b.get('id')})")
        else:
            print(f"❌ Could not fetch boards. Error: {resp.text}")

if __name__ == "__main__":
    asyncio.run(test_pinterest())
