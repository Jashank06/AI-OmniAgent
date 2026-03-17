import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch_persistent_context(
            "/Users/Jay/Projects/Personal LLM/OmniAgent/tmp/job_bot_browser_data/shine",
            headless=True,
        )
        page = browser.pages[0] if browser.pages else await browser.new_page()
        print("Navigating to Shine...")
        await page.goto("https://www.shine.com", wait_until="domcontentloaded")
        
        # Check matching elements for old success_indicator
        sel = "[class*='user-profile'], a[href*='myshine'], [class*='logged']"
        count = await page.locator(sel).count()
        print(f"Matched {count} elements for '{sel}'")
        
        for i in range(count):
            loc = page.locator(sel).nth(i)
            visible = await loc.is_visible()
            html = await loc.evaluate("el => el.outerHTML")
            print(f"[{i}] Visible: {visible}\n{html}\n")
            
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
