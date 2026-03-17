import asyncio
from playwright.async_api import async_playwright
import sys
import os

# Mock the pieces we need or use a standalone script
async def main():
    async with async_playwright() as p:
        user_data_dir = "/Users/Jay/Projects/Personal LLM/OmniAgent/tmp/job_bot_browser_data/shine"
        browser = await p.chromium.launch_persistent_context(
            user_data_dir,
            headless=True,
            args=["--disable-blink-features=AutomationControlled"]
        )
        page = browser.pages[0] if browser.pages else await browser.new_page()
        
        search_url = "https://www.shine.com/job-search/software-engineer-jobs?q=Software+Engineer&sort=1"
        print(f"Navigating to {search_url}...")
        await page.goto(search_url, wait_until="domcontentloaded")
        await asyncio.sleep(5)
        
        # Selectors from registry (manually copied here for testing)
        card_sel = "div[itemprop='itemListElement'], div[class*='jobCardNova_jobCard']"
        title_sel = "h3 a, h2 a, a.jobCardNova_title, [class*='jobCardNova_title'] a, a.job_title"
        
        cards = await page.query_selector_all(card_sel)
        print(f"Found {len(cards)} cards.")
        
        for i, card in enumerate(cards[:5]):
            print(f"--- Card {i+1} ---")
            title_el = await card.query_selector(title_sel)
            title = await title_el.inner_text() if title_el else "NOT FOUND"
            href = await title_el.get_attribute("href") if title_el else "NOT FOUND"
            
            # Check meta fallback
            meta_url = await card.query_selector("meta[itemprop='url']")
            meta_href = await meta_url.get_attribute("content") if meta_url else "NOT FOUND"
            
            meta_name = await card.query_selector("meta[itemprop='name']")
            meta_title = await meta_name.get_attribute("content") if meta_name else "NOT FOUND"
            
            print(f"  Selector Title: {title}")
            print(f"  Selector URL  : {href}")
            print(f"  Meta Title    : {meta_title}")
            print(f"  Meta URL      : {meta_href}")

        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
