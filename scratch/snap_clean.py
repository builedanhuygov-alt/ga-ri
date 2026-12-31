import asyncio
import os
import shutil
from playwright.async_api import async_playwright

PREVIEW_URL = "https://gari-team-qc4jwb6bc-bui11.vercel.app/frontend2/index.html"
ARTIFACT_DIR = r"C:\Users\danhu\.gemini\antigravity\brain\4932f102-fc7b-495e-bd8b-3bd2a472b2db"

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
        context = await browser.new_context(
            viewport={"width": 1366, "height": 920},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()
        if token:
            async def handle_route(route):
                headers = route.request.headers.copy()
                if "vercel.app" in route.request.url:
                    headers["x-vercel-trusted-oidc-idp-token"] = token
                await route.continue_(headers=headers)
            await page.route("**/*", handle_route)

        await page.goto(PREVIEW_URL, wait_until="networkidle", timeout=30000)
        
        # Click cookie accept if visible
        try:
            cookie_btn = page.locator("button:has-text('Chấp nhận tất cả')")
            if await cookie_btn.is_visible(timeout=2000):
                await cookie_btn.click()
                await page.wait_for_timeout(500)
        except Exception:
            pass
            
        await page.wait_for_timeout(2000)
        shot = "scratch/gari3_desktop_clean.png"
        await page.screenshot(path=shot, full_page=False)
        dest = os.path.join(ARTIFACT_DIR, "gari3_desktop_clean.png")
        shutil.copy2(shot, dest)
        print("Clean screenshot saved!")
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
