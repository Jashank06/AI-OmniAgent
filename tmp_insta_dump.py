import asyncio
from playwright.async_api import async_playwright
import os
from dotenv import load_dotenv

load_dotenv()

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        page = await context.new_page()
        
        print("Logging in...")
        await page.goto("https://www.instahyre.com/login/")
        await page.fill("input#email", os.getenv("INSTAHYRE_EMAIL"))
        await page.fill("input#password", os.getenv("INSTAHYRE_PASSWORD"))
        await page.click("button[type='submit']")
        await page.wait_for_selector(".opportunity-card", timeout=15000)
        
        print("Logged in, getting cards...")
        cards = await page.query_selector_all(".opportunity-card")
        if cards:
            print("Found card!")
            html = await cards[0].inner_html()
            with open("tmp_card.html", "w") as f:
                f.write(html)
            print("Wrote to tmp_card.html")
        else:
            print("No cards found.")
        
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
