import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        user_data_dir = "/Users/Jay/Projects/Personal LLM/OmniAgent/tmp/job_bot_browser_data/wellfound"
        
        # Launch with standard bot evasion args
        browser = await p.chromium.launch_persistent_context(
            user_data_dir,
            headless=True,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-features=IsolateOrigins,site-per-process",
            ],
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        
        page = browser.pages[0] if browser.pages else await browser.new_page()
        
        print("Navigating to Wellfound login...")
        await page.goto("https://wellfound.com/login", wait_until="domcontentloaded", timeout=60000)
        
        # Wait a bit to let any bot challenges load
        print("Waiting 10s for potential Cloudflare/challenges...")
        await asyncio.sleep(10)
        
        # Take a screenshot
        screenshot_path = "/Users/Jay/Projects/Personal LLM/OmniAgent/tmp/debug_wellfound_login.png"
        await page.screenshot(path=screenshot_path, full_page=True)
        print(f"Screenshot saved to {screenshot_path}")
        
        # Save HTML
        html_path = "/Users/Jay/Projects/Personal LLM/OmniAgent/tmp/debug_wellfound_login.html"
        html = await page.content()
        with open(html_path, "w") as f:
            f.write(html)
        print(f"HTML saved to {html_path}")
        
        # Check what fields are actually present
        email_sel = "input#user_email, input[name='user[email]'], input[type='email']"
        email_count = await page.locator(email_sel).count()
        print(f"Email fields found: {email_count}")
        
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
