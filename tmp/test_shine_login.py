import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch_persistent_context(
            "/Users/Jay/Projects/Personal LLM/OmniAgent/tmp/job_bot_browser_data/shine",
            headless=True,
            args=[
                "--disable-blink-features=AutomationControlled",
            ]
        )
        page = browser.pages[0] if browser.pages else await browser.new_page()
        
        print("Navigating to Shine login...")
        await page.goto("https://www.shine.com/login/", wait_until="domcontentloaded")
        await asyncio.sleep(5)
        
        print("Checking for login fields...")
        selectors = [
            "input#id_email_login", "input#email", "input[name='email']", 
            "input[type='email']", "input#id_password", "button.cls_base_1_pw_login_btn"
        ]
        
        for s in selectors:
            count = await page.locator(s).count()
            print(f"Locator '{s}' found {count} times.")
            
        await page.screenshot(path="/Users/Jay/Projects/Personal LLM/OmniAgent/tmp/debug_shine_login.png", full_page=True)
        
        html_path = "/Users/Jay/Projects/Personal LLM/OmniAgent/tmp/debug_shine_login.html"
        with open(html_path, "w") as f:
            f.write(await page.content())
            
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
