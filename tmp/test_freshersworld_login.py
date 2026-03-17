import asyncio
import os
from playwright.async_api import async_playwright
from dotenv import load_dotenv

async def main():
    load_dotenv()
    email = os.getenv("FRESHERSWORLD_EMAIL")
    password = os.getenv("FRESHERSWORLD_PASSWORD")
    
    if not email or not password:
        print("❌ Credentials not found in .env")
        return

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()
        
        url = "https://www.freshersworld.com/login"
        print(f"Navigating to {url}...")
        await page.goto(url, wait_until="networkidle")
        await asyncio.sleep(2)
        
        # Selectors from registry (expanded)
        email_sel = "input#emailview, input#emailpop, input#email, input[name='Login[email]'], input[name='email']"
        pass_sel = "input#passwordview, input#passwordpop, input#password, input[name='Login[password]'], input[name='password']"
        submit_sel = "button#loginSubmitView, button#loginSubmitpop, input#loginSubmitpop, input#loginSubmitView, button[type='submit'], button:has-text('Login')"
        
        print(f"Checking for email field visibility: {email_sel}...")
        input_el = page.locator(email_sel).first
        if not await input_el.is_visible(timeout=2000):
            print("ℹ️ Email field not immediately visible. Attempting to click Login trigger...")
            # Try potential triggers
            triggers = ["button:has-text('Login')", "a:has-text('Login')", "text='Login'"]
            for trig in triggers:
                try:
                    btn = page.locator(trig).first
                    if await btn.is_visible(timeout=1000):
                        print(f"🖱️ Clicking trigger: {trig}")
                        await btn.click()
                        await asyncio.sleep(2)
                        if await input_el.is_visible(timeout=2000):
                            print("✅ Email field is now visible")
                            break
                except Exception:
                    continue
        
        if await input_el.is_visible():
            await input_el.fill(email)
            print("✅ Email filled")
        else:
            print("❌ Email field still not visible")
            await page.screenshot(path="tmp/debug/freshersworld_login_not_visible.png")
            await browser.close()
            return
            
        print(f"Typing password into {pass_sel}...")
        pass_el = page.locator(pass_sel).first
        await pass_el.fill(password)
        print("✅ Password filled")
        
        print(f"Clicking submit with force: {submit_sel}...")
        submit_el = page.locator(submit_sel).first
        await submit_el.click(force=True)
        
        print("Waiting for login success...")
        # Check for success indicators
        success_indicators = ["[class*='profile']", "a[href*='dashboard']", "[class*='logged']", ".user-name"]
        success_found = False
        for _ in range(15):
            for sel in success_indicators:
                if await page.locator(sel).first.is_visible(timeout=500):
                    print(f"✨ Login successful! Found: {sel}")
                    success_found = True
                    break
            if success_found: break
            await asyncio.sleep(1)
            
        if not success_found:
            print("❌ Login success indicator not found")
            await page.screenshot(path="tmp/debug/freshersworld_login_final_verify.png")
            
        await asyncio.sleep(2)
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
