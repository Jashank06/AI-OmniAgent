import asyncio
from playwright.async_api import async_playwright

async def run():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.goto("https://www.instahyre.com/login/")
        await page.wait_for_timeout(3000)
        html = await page.content()
        with open("instahyre_login.html", "w") as f:
            f.write(html)
        await browser.close()

asyncio.run(run())
