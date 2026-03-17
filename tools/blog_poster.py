"""
blog_poster.py
──────────────
OmniAgent Multi-Platform Blog Poster.
Supports: Medium, Dev.to, Hashnode, Substack, LinkedIn, Ghost.

Usage:
    python3 tools/blog_poster.py --platform medium --title "My Title" --body "My Body"
    python3 tools/blog_poster.py --platform all --title "Title" --body "Body"
"""

import os
import sys
import asyncio
import json
import argparse
import httpx
from datetime import datetime

# Add parent dir to path for internal imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from playwright.async_api import async_playwright

# ── Credentials ───────────────────────────────────────────────────────────────
MEDIUM_TOKEN    = os.environ.get("MEDIUM_INTEGRATION_TOKEN", "")
MEDIUM_AUTHOR_ID = os.environ.get("MEDIUM_AUTHOR_ID", "")
DEVTO_API_KEY   = os.environ.get("DEVTO_API_KEY", "")
HASHNODE_TOKEN  = os.environ.get("HASHNODE_TOKEN", "")
GHOST_ADMIN_KEY = os.environ.get("GHOST_ADMIN_API_KEY", "")
GHOST_URL       = os.environ.get("GHOST_API_URL", "")

# For Browser based (LinkedIn/Substack)
LINKEDIN_EMAIL  = os.environ.get("LINKEDIN_EMAIL", "")
LINKEDIN_PASS   = os.environ.get("LINKEDIN_PASSWORD", "")
SUBSTACK_EMAIL  = os.environ.get("SUBSTACK_EMAIL", "")
SUBSTACK_PASS   = os.environ.get("SUBSTACK_PASSWORD", "")

# ── API Posters ──────────────────────────────────────────────────────────────
async def post_to_medium(title: str, body: str) -> bool:
    if not MEDIUM_TOKEN:
        print("⏩ Medium: No token found.")
        return False
    
    # 1. Get user ID if not provided
    user_id = MEDIUM_AUTHOR_ID
    if not user_id:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                "https://api.medium.com/v1/me",
                headers={"Authorization": f"Bearer {MEDIUM_TOKEN}"}
            )
            if resp.status_code == 200:
                user_id = resp.json()["data"]["id"]
            else:
                print(f"❌ Medium: Auth failed: {resp.text}")
                return False

    # 2. Post
    async with httpx.AsyncClient() as client:
        url = f"https://api.medium.com/v1/users/{user_id}/posts"
        data = {
            "title": title,
            "contentFormat": "markdown",
            "content": body,
            "publishStatus": "public"
        }
        resp = await client.post(
            url,
            headers={"Authorization": f"Bearer {MEDIUM_TOKEN}"},
            json=data
        )
        if resp.status_code in [200, 201]:
            print("   ✅ Medium: Post published!")
            return True
        else:
            print(f"   ❌ Medium: Post failed: {resp.text}")
            return False

async def post_to_devto(title: str, body: str) -> bool:
    if not DEVTO_API_KEY:
        print("⏩ Dev.to: No API key found.")
        return False
    
    async with httpx.AsyncClient() as client:
        url = "https://dev.to/api/articles"
        data = {
            "article": {
                "title": title,
                "published": True,
                "body_markdown": body,
                "tags": ["android", "ai", "marketing"]
            }
        }
        resp = await client.post(
            url,
            headers={"api-key": DEVTO_API_KEY},
            json=data
        )
        if resp.status_code in [200, 201]:
            print("   ✅ Dev.to: Post published!")
            return True
        else:
            print(f"   ❌ Dev.to: Post failed: {resp.text}")
            return False

async def post_to_hashnode(title: str, body: str, publication_id: str = None) -> bool:
    if not HASHNODE_TOKEN:
        print("⏩ Hashnode: No token found.")
        return False
    
    # Hashnode GraphQL API (v2)
    url = "https://gql.hashnode.com"
    headers = {
        "Authorization": f"Bearer {HASHNODE_TOKEN}" if not HASHNODE_TOKEN.startswith("Bearer") else HASHNODE_TOKEN,
        "Content-Type": "application/json"
    }
    
    # 1. Get publication ID if not provided
    if not publication_id:
        me_query = "{ me { publications(first: 1) { edges { node { id } } } } }"
        async with httpx.AsyncClient() as client:
            try:
                resp = await client.post(url, headers=headers, json={"query": me_query})
                print(f"DEBUG Hashnode Status: {resp.status_code}")
                print(f"DEBUG Hashnode Body: {resp.text}")
                if resp.status_code == 200:
                    resp_json = resp.json()
                    data = resp_json.get("data", {}).get("me", {})
                    if data and data.get("publications"):
                        edges = data["publications"].get("edges", [])
                        if edges: 
                            publication_id = edges[0]["node"]["id"]
                            print(f"   ✅ Hashnode: Found publication ID: {publication_id}")
                else:
                    print(f"DEBUG Hashnode Error Body: {resp.text}")
            except Exception as e:
                print(f"❌ Hashnode Connection Error: {e}")
                return False
            
        if not publication_id:
            print("❌ Hashnode: Could not fetch publication ID. Please ensure you have a Publication created.")
            return False
        
    # 2. Publish
    print(f"✍️ Hashnode: Publishing to {publication_id}...")

    # 2. Publish
    mutation = """
    mutation PublishPost($input: PublishPostInput!) {
      publishPost(input: $input) {
        post { id url }
      }
    }
    """
    variables = {
        "input": {
            "title": title,
            "contentMarkdown": body,
            "publicationId": publication_id,
            "tags": []
        }
    }
    async with httpx.AsyncClient() as client:
        resp = await client.post(url, headers=headers, json={"query": mutation, "variables": variables})
        if resp.status_code == 200 and "errors" not in resp.json():
            print("   ✅ Hashnode: Post published!")
            return True
        else:
            print(f"   ❌ Hashnode: Post failed: {resp.text}")
            return False

async def post_to_ghost(title: str, body: str) -> bool:
    if not GHOST_ADMIN_KEY or not GHOST_URL:
        print("⏩ Ghost: No API key or URL found.")
        return False
    print("   ⚠️ Ghost: Admin API requires JWT generation. Implementation pending.")
    return False

async def post_to_substack(title: str, body: str, headless=True) -> bool:
    if not SUBSTACK_EMAIL or not SUBSTACK_PASS:
        print("⏩ Substack: No credentials found.")
        return False
    print("   ⚠️ Substack: Automation pending.")
    return False

# ── Browser Posters ───────────────────────────────────────────────────────────
async def post_to_linkedin(title: str, body: str, headless=True) -> bool:
    if not LINKEDIN_EMAIL or not LINKEDIN_PASS:
        print("⏩ LinkedIn: No credentials found.")
        return False
    
    print("🔐 LinkedIn: Logging in...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        context = await browser.new_context()
        page = await context.new_page()
        
        try:
            await page.goto("https://www.linkedin.com/login")
            await page.fill("#username", LINKEDIN_EMAIL)
            await page.fill("#password", LINKEDIN_PASS)
            await page.click("button[type='submit']")
            
            # Wait for home or feed
            await page.wait_for_url("**/feed/**", timeout=30000)
            print("✍️ LinkedIn: Creating article...")
            
            # This is an oversimplification as LinkedIn Article UI is complex
            # We target the 'Write article' button on home
            await page.click("button:has-text('Write article')")
            await page.wait_for_load_state("networkidle")
            
            # UI interaction here for title/body
            print("   ⚠️ LinkedIn: Article UI is complex. Playwright needs specific selectors.")
            return False
            
        except Exception as e:
            print(f"❌ LinkedIn Error: {e}")
            return False
        finally:
            await browser.close()

# ── Main Runner ───────────────────────────────────────────────────────────────
async def run_blog_poster(platform="all", title=None, body=None, headless=True):
    if not title or not body:
        print("❌ Error: Title and Body are required.")
        return

    print(f"🚀 Cross-posting to: {platform.upper()}")
    
    tasks = []
    if platform in ["medium", "all"]:
        tasks.append(post_to_medium(title, body))
    if platform in ["devto", "all"]:
        tasks.append(post_to_devto(title, body))
    if platform in ["hashnode", "all"]:
        tasks.append(post_to_hashnode(title, body))
    if platform in ["ghost", "all"]:
        tasks.append(post_to_ghost(title, body))
    if platform in ["substack", "all"]:
        tasks.append(post_to_substack(title, body, headless=headless))
    if platform in ["linkedin", "all"]:
        tasks.append(post_to_linkedin(title, body, headless=headless))
        
    await asyncio.gather(*tasks)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="OmniAgent Ultimate Blog Poster")
    parser.add_argument("--platform", type=str, default="all", help="Target platform (medium, devto, hashnode, linkedin, all)")
    parser.add_argument("--title", type=str, help="Post Title")
    parser.add_argument("--body", type=str, help="Post Body (Markdown)")
    parser.add_argument("--headless", action="store_true", help="Run browser in headless mode")
    
    args = parser.parse_args()
    
    asyncio.run(run_blog_poster(
        platform=args.platform,
        title=args.title,
        body=args.body,
        headless=args.headless
    ))
