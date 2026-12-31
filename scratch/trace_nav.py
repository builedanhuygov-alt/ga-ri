import asyncio
import os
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
            
        page.on("framenavigated", lambda f: print("[NAVIGATED]", f.url) if f == page.main_frame else None)
        page.on("console", lambda m: print("[CONSOLE]", m.type, m.text.encode('ascii', 'replace').decode('ascii')))
        page.on("pageerror", lambda e: print("[PAGEERROR]", str(e).encode('ascii', 'replace').decode('ascii')))
        
        print("Navigating...")
        await page.goto(PREVIEW_URL, wait_until="networkidle", timeout=30000)
        await page.wait_for_timeout(2000)
        print("Final URL:", page.url)
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
