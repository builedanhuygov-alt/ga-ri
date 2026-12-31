import asyncio
import os
import sys
from playwright.async_api import async_playwright

PREVIEW_URL = "https://gari-team-qmf6ifzw8-bui11.vercel.app/frontend2/index.html"

def get_oidc_token():
    if os.path.exists(".env.local"):
        with open(".env.local", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("VERCEL_OIDC_TOKEN="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None

async def main():
    token = get_oidc_token()
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1366, "height": 850})
        page = await context.new_page()
        
        if token:
            async def handle_route(route):
                headers = route.request.headers.copy()
                if "vercel.app" in route.request.url:
                    headers["x-vercel-trusted-oidc-idp-token"] = token
                await route.continue_(headers=headers)
            await page.route("**/*", handle_route)
            
        print("Navigating...")
        await page.goto(PREVIEW_URL, wait_until="load", timeout=30000)
        await page.wait_for_timeout(2000)
        await page.screenshot(path="scratch/debug_page.png")
        print("Page title:", await page.title())
        content = await page.content()
        print("Content length:", len(content))
        with open("scratch/debug_content.html", "w", encoding="utf-8") as f:
            f.write(content)
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
