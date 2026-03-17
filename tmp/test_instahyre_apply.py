import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        user_data_dir = "/Users/Jay/Projects/Personal LLM/OmniAgent/tmp/job_bot_browser_data/instahyre"
        browser = await p.chromium.launch_persistent_context(
            user_data_dir,
            headless=True,
            args=["--disable-blink-features=AutomationControlled"]
        )
        
        page = browser.pages[0] if browser.pages else await browser.new_page()
        
        print("Navigating...")
        await page.goto("https://www.instahyre.com/job-412554-staff-engineer-java-at-rakuten-2-bangalore/", wait_until="domcontentloaded")
        await asyncio.sleep(3)
        
        apply_btn = page.locator("button.btn-primary:has-text('Apply'), button.btn-lg:has-text('Apply')").first
        
        if await apply_btn.is_visible():
            print("Found Apply button. Clicking...")
            await apply_btn.scroll_into_view_if_needed()
            await apply_btn.click(force=True)
            print("Clicked! Waiting 8 seconds...")
            await asyncio.sleep(8)
            
            html = await page.content()
            if "Application sent" in html or "Applied" in html:
                print("SUCCESS TEXT IN HTML!")
            else:
                print("No success text found.")
                
            await page.screenshot(path="/Users/Jay/Projects/Personal LLM/OmniAgent/tmp/debug_instahyre_after_click.png", full_page=True)
            print("Screenshot saved to tmp/debug_instahyre_after_click.png")
            
            texts = await page.evaluate("""() => {
                const results = [];
                document.querySelectorAll('*').forEach(el => {
                    if(el.children.length === 0 && el.textContent.trim()) {
                        const txt = el.textContent.trim().toLowerCase();
                        if(txt.includes('appli') || txt.includes('sent') || txt.includes('success')) {
                            results.push(el.outerHTML);
                        }
                    }
                });
                return results;
            }""")
            print("\nRelevant text found in DOM after click:")
            for t in texts:
                print(t)
        else:
            print("Apply button not visible.")
            
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
