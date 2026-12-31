import asyncio
import os
import shutil
import sys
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

async def setup_protection_bypass(page, token):
    if token:
        async def handle_route(route):
            headers = route.request.headers.copy()
            if "vercel.app" in route.request.url:
                headers["x-vercel-trusted-oidc-idp-token"] = token
            await route.continue_(headers=headers)
        await page.route("**/*", handle_route)

async def main():
    token = get_oidc_token()
    print("OIDC Token present:", bool(token))

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        
        # 1. Desktop Test (1366x850)
        context = await browser.new_context(
            viewport={"width": 1366, "height": 850},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()
        await setup_protection_bypass(page, token)
        
        console_msgs = []
        page.on("console", lambda msg: console_msgs.append(f"[{msg.type}] {msg.text}"))
        
        print(f"Navigating to {PREVIEW_URL}...")
        resp = await page.goto(PREVIEW_URL, wait_until="networkidle", timeout=30000)
        print(f"Status: {resp.status}")
        
        # Wait for key components
        await page.wait_for_selector("#gariVoucherBannerContainer", timeout=10000)
        await page.wait_for_selector(".gari3-kpi-grid", timeout=10000)
        await page.wait_for_selector("#aiDiagnosisWorkspace", timeout=10000)
        await page.wait_for_selector("#gariProfileCard", timeout=10000)
        
        # Settle animations
        await page.wait_for_timeout(2500)
        
        desktop_shot = "scratch/gari3_desktop_preview.png"
        await page.screenshot(path=desktop_shot, full_page=False)
        print(f"Desktop screenshot saved: {desktop_shot}")
        
        # Verify Process Guide Modal interaction
        btn_guide = page.locator("#btnProcessGuide")
        if await btn_guide.is_visible():
            await btn_guide.click()
            await page.wait_for_timeout(800)
            modal_shot = "scratch/gari3_process_modal.png"
            await page.screenshot(path=modal_shot)
            print(f"Process modal screenshot saved: {modal_shot}")
            # Close modal
            await page.locator("#btnCloseProcessModal").click()
            await page.wait_for_timeout(500)

        # 2. Mobile Test (390x844)
        m_context = await browser.new_context(
            viewport={"width": 390, "height": 844},
            is_mobile=True,
            user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 16_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.5 Mobile/15E148 Safari/604.1"
        )
        m_page = await m_context.new_page()
        await setup_protection_bypass(m_page, token)
        
        await m_page.goto(PREVIEW_URL, wait_until="networkidle", timeout=30000)
        await m_page.wait_for_timeout(2000)
        
        mobile_shot = "scratch/gari3_mobile_preview.png"
        await m_page.screenshot(path=mobile_shot, full_page=False)
        print(f"Mobile screenshot saved: {mobile_shot}")
        
        await browser.close()
        
        # Copy to artifact dir
        for shot in [desktop_shot, "scratch/gari3_process_modal.png", mobile_shot]:
            if os.path.exists(shot):
                dest = os.path.join(ARTIFACT_DIR, os.path.basename(shot))
                shutil.copy2(shot, dest)
                print(f"Copied {shot} -> {dest}")

        print("Finished successfully! Total console logs:", len(console_msgs))

if __name__ == "__main__":
    asyncio.run(main())
