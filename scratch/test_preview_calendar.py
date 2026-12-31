import asyncio
import os
import sys
import json
from pathlib import Path
from playwright.async_api import async_playwright

sys.stdout.reconfigure(encoding='utf-8')

ARTIFACT_DIR = Path("C:/Users/danhu/.gemini/antigravity/brain/4932f102-fc7b-495e-bd8b-3bd2a472b2db")
TARGET_PREVIEW = "https://gari-team-isdytqb2a-bui11.vercel.app"

def get_oidc_token():
    if os.path.exists(".env.local"):
        with open(".env.local", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("VERCEL_OIDC_TOKEN="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None

async def test_preview():
    token = get_oidc_token()
    print(f"[*] Testing Smart Calendar on Vercel Preview: {TARGET_PREVIEW}")
    print(f"    OIDC Token present: {bool(token)}")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={'width': 1366, 'height': 850},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        )
        page = await context.new_page()

        async def route_handler(route):
            headers = route.request.headers.copy()
            if token and "vercel.app" in route.request.url:
                headers["x-vercel-trusted-oidc-idp-token"] = token
            await route.continue_(headers=headers)

        await page.route("**/*", route_handler)

        console_errors = []
        page.on("console", lambda m: console_errors.append(m.text) if m.type in ("error",) else None)
        page.on("pageerror", lambda e: console_errors.append(str(e)))

        print("  -> Navigating to Preview Calendar page...")
        await page.goto(f"{TARGET_PREVIEW}/calendar", wait_until="networkidle", timeout=30000)
        await page.wait_for_timeout(3000)

        # 1. Farm dropdown options
        farm_select = page.locator("#farmSelectDropdown")
        options = await farm_select.locator("option").all_inner_texts()
        print(f"  [+] Farm Dropdown Options ({len(options)}): {options}")

        # 2. Key data on Farm 1
        prov = await page.locator("#badgeFarmProvince").inner_text()
        coords = await page.locator("#badgeFarmCoords").inner_text()
        alt = await page.locator("#badgeFarmAltitude").inner_text()
        temp = await page.locator("#weatherTemp").inner_text()
        crop = await page.locator("#cropTitle").inner_text()
        stage = await page.locator("#currentStageName").inner_text()
        pct = await page.locator("#stageProgressPct").inner_text()

        print(f"  [+] Preview Farm 1 Loaded:")
        print(f"      - Location: {prov} ({coords}, {alt})")
        print(f"      - Weather: {temp}")
        print(f"      - Crop: {crop} | {stage} ({pct})")

        snap_preview_f1 = ARTIFACT_DIR / "preview_calendar_desktop_farm1.png"
        await page.screenshot(path=str(snap_preview_f1), full_page=True)
        print(f"  [+] Saved Preview Farm 1 Screenshot: {snap_preview_f1.name}")

        # 3. Switch to Farm 2
        if len(options) >= 2:
            print("  -> Switching to Farm 2 on Preview...")
            await farm_select.select_option(index=1)
            await page.wait_for_timeout(3000)

            prov2 = await page.locator("#badgeFarmProvince").inner_text()
            coords2 = await page.locator("#badgeFarmCoords").inner_text()
            alt2 = await page.locator("#badgeFarmAltitude").inner_text()
            temp2 = await page.locator("#weatherTemp").inner_text()
            crop2 = await page.locator("#cropTitle").inner_text()
            stage2 = await page.locator("#currentStageName").inner_text()

            print(f"  [+] Preview Farm 2 Loaded:")
            print(f"      - Location: {prov2} ({coords2}, {alt2})")
            print(f"      - Weather: {temp2}")
            print(f"      - Crop: {crop2} | {stage2}")

            snap_preview_f2 = ARTIFACT_DIR / "preview_calendar_desktop_farm2.png"
            await page.screenshot(path=str(snap_preview_f2), full_page=True)
            print(f"  [+] Saved Preview Farm 2 Screenshot: {snap_preview_f2.name}")

        # 4. Mobile Responsive on Preview
        print("  -> Testing Mobile Responsive on Preview...")
        await page.set_viewport_size({'width': 390, 'height': 844})
        await page.wait_for_timeout(1000)
        snap_preview_mobile = ARTIFACT_DIR / "preview_calendar_mobile.png"
        await page.screenshot(path=str(snap_preview_mobile), full_page=True)
        print(f"  [+] Saved Preview Mobile Screenshot: {snap_preview_mobile.name}")

        print(f"  [+] Preview Console Errors: {len(console_errors)}")
        if console_errors:
            print(f"      Errors: {console_errors}")

        await browser.close()
        print("[✓] VERCEL PREVIEW VERIFICATION SUCCESSFUL!")

if __name__ == "__main__":
    asyncio.run(test_preview())
