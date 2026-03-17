import asyncio
from playwright.async_api import async_playwright
import os

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch_persistent_context(
            "/Users/Jay/Projects/Personal LLM/OmniAgent/tmp/job_bot_browser_data/shine",
            headless=True,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-features=IsolateOrigins,site-per-process",
            ]
        )
        page = browser.pages[0] if browser.pages else await browser.new_page()
        
        print("1. Checking login URL...")
        await page.goto("https://www.shine.com/login/", wait_until="domcontentloaded")
        await asyncio.sleep(2)
        print(f"Current URL after navigating to login: {page.url}")
        
        print("\n2. Checking Search Page...")
        search_url = "https://www.shine.com/job-search/data-scientist-jobs?q=Data+Scientist&sort=1"
        await page.goto(search_url, wait_until="domcontentloaded")
        await asyncio.sleep(3)
        
        # Extract potential job cards
        cards = await page.evaluate("""() => {
            const results = [];
            // Try to find elements that look like job cards
            const maybeCards = document.querySelectorAll('div[class*="jobCard"], div[class*="jobTuple"], div.jobCard_jobCard__jjUmu, [itemprop="itemListElement"]');
            
            for(const card of maybeCards) {
                const titleEl = card.querySelector('a, h2, h3');
                results.push({
                    className: card.className,
                    titleText: titleEl ? titleEl.innerText : 'Unknown Title',
                    href: titleEl && titleEl.href ? titleEl.href : 'No href'
                });
            }
            return results;
        }""")
        
        print(f"Found {len(cards)} potential job cards.")
        for i, c in enumerate(cards[:10]):
            print(f"[{i}] Class: {c['className']}\n    Title: {c['titleText']}\n    Link: {c['href']}")
            
        await page.screenshot(path="/Users/Jay/Projects/Personal LLM/OmniAgent/tmp/debug_shine_search.png", full_page=True)
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
