import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch_persistent_context(
            "/Users/Jay/Projects/Personal LLM/OmniAgent/tmp/job_bot_browser_data/shine",
            headless=True,
        )
        page = browser.pages[0] if browser.pages else await browser.new_page()
        print("Checking Search Page...")
        search_url = "https://www.shine.com/job-search/data-scientist-jobs?q=Data+Scientist&sort=1"
        await page.goto(search_url, wait_until="domcontentloaded")
        await asyncio.sleep(3)
        
        cards = await page.evaluate("""() => {
            const results = [];
            document.querySelectorAll('div[itemprop="itemListElement"]').forEach(card => {
                const titleEl = card.querySelector('a, h2, h3');
                results.push(titleEl ? titleEl.innerText : 'Unknown');
            });
            return results;
        }""")
        
        print(f"Found {len(cards)} items with itemprop='itemListElement':")
        for i, c in enumerate(cards[:10]): print(c)
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
