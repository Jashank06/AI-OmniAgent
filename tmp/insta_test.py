import asyncio
import logging
import sys
import os

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.config import settings
from tools.instagram_impl import post_image_impl
import httpx

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

LAST_FB_PHOTO_ID = "122103431313283190"

async def run_test():
    print(f"🚀 Testing Instagram post with Facebook photo: {LAST_FB_PHOTO_ID}")
    
    # 1. Get the public URL from Facebook
    token = settings.facebook_page_access_token
    url = f"https://graph.facebook.com/v19.0/{LAST_FB_PHOTO_ID}"
    
    async with httpx.AsyncClient() as client:
        resp = await client.get(url, params={
            "fields": "images,source",
            "access_token": token
        })
        if not resp.is_success:
            print(f"❌ Failed to get photo URL from Facebook: {resp.text}")
            return
        
        data = resp.json()
        public_url = data.get("images", [{}])[0].get("source") or data.get("source")
        
        if not public_url:
            print("❌ No public URL found in Facebook response.")
            return
            
        print(f"🔗 Extracted URL: {public_url[:50]}...")
        
        # 2. Post to Instagram
        caption = "Testing Instagram post with recent Facebook image! 🚀 #EmailSenderPro #Automation"
        try:
            result = await post_image_impl(image_url=public_url, caption=caption)
            print(f"Instagram Result: {result}")
        except Exception as e:
            print(f"❌ Instagram Error: {e}")

if __name__ == "__main__":
    asyncio.run(run_test())
