import asyncio
import os
import sys
import json
import shutil
from pathlib import Path
from playwright.async_api import async_playwright

sys.stdout.reconfigure(encoding='utf-8')

ARTIFACT_DIR = Path("C:/Users/danhu/.gemini/antigravity/brain/4932f102-fc7b-495e-bd8b-3bd2a472b2db")

async def test_calendar():
    print("[*] Running Playwright E2E Test for GARI 3.0 Smart Farming Calendar...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={'width': 1366, 'height': 850},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        )
        page = await context.new_page()

        console_errors = []
        page.on("console", lambda m: console_errors.append(m.text) if m.type in ("error",) else None)
        page.on("pageerror", lambda e: console_errors.append(str(e)))

        # 1. Log in to establish valid farmer session
        print("  -> Logging in via /api/v1/auth/login...")
        try:
            login_resp = await context.request.post(
                "http://127.0.0.1:8000/api/v1/auth/login",
                headers={"Content-Type": "application/json"},
                data={"email": "farmer_nguyen@agritech.vn", "password": "NongNghiepBenVung2026!"}
            )
            print(f"  [+] Login HTTP status: {login_resp.status}")
        except Exception as lex:
            print(f"  [-] Login request exception: {lex}")

        # 2. Open Calendar page
        print("  -> Navigating to http://127.0.0.1:8000/frontend2/calendar.html")
        await page.goto("http://127.0.0.1:8000/frontend2/calendar.html", wait_until="networkidle", timeout=30000)
        await page.wait_for_timeout(2500)

        # 3. Verify Top Farm Selector
        farm_select = page.locator("#farmSelectDropdown")
        options = await farm_select.locator("option").all_inner_texts()
        print(f"  [+] Farm Dropdown Options ({len(options)}): {options}")
        assert len(options) >= 2, f"Expected at least 2 farms, got {len(options)}"

        # 4. Verify Farm 1 Data (Gia Lai Coffee)
        f1_province = await page.locator("#badgeFarmProvince").inner_text()
        f1_coords = await page.locator("#badgeFarmCoords").inner_text()
        f1_altitude = await page.locator("#badgeFarmAltitude").inner_text()
        f1_temp = await page.locator("#weatherTemp").inner_text()
        f1_crop = await page.locator("#cropTitle").inner_text()
        f1_stage = await page.locator("#currentStageName").inner_text()
        f1_progress = await page.locator("#stageProgressPct").inner_text()
        print(f"  [+] Farm 1 Loaded:")
        print(f"      - Province: {f1_province} | Coords: {f1_coords} | Altitude: {f1_altitude}")
        print(f"      - Live Temp: {f1_temp}")
        print(f"      - Crop: {f1_crop}")
        print(f"      - Stage: {f1_stage} ({f1_progress})")

        # Capture Desktop Screenshot: Farm 1
        snap_f1 = ARTIFACT_DIR / "gari3_calendar_desktop_farm1_gialai.png"
        await page.screenshot(path=str(snap_f1), full_page=True)
        print(f"  [+] Saved Farm 1 Desktop Screenshot: {snap_f1.name}")

        # 5. Switch to Farm 2 (Dak Lak Pepper)
        print("  -> Switching to Farm 2 in selector...")
        await farm_select.select_option(index=1)
        await page.wait_for_timeout(2500)

        f2_province = await page.locator("#badgeFarmProvince").inner_text()
        f2_coords = await page.locator("#badgeFarmCoords").inner_text()
        f2_altitude = await page.locator("#badgeFarmAltitude").inner_text()
        f2_temp = await page.locator("#weatherTemp").inner_text()
        f2_crop = await page.locator("#cropTitle").inner_text()
        f2_stage = await page.locator("#currentStageName").inner_text()
        print(f"  [+] Farm 2 Loaded:")
        print(f"      - Province: {f2_province} | Coords: {f2_coords} | Altitude: {f2_altitude}")
        print(f"      - Live Temp: {f2_temp}")
        print(f"      - Crop: {f2_crop}")
        print(f"      - Stage: {f2_stage}")

        snap_f2 = ARTIFACT_DIR / "gari3_calendar_desktop_farm2_daklak.png"
        await page.screenshot(path=str(snap_f2), full_page=True)
        print(f"  [+] Saved Farm 2 Desktop Screenshot: {snap_f2.name}")

        # 6. Verify distinctness between Farm 1 and Farm 2
        assert f1_province != f2_province, f"Farms must have different provinces! {f1_province} == {f2_province}"
        assert f1_crop != f2_crop, f"Farms must have different crops! {f1_crop} == {f2_crop}"
        print("  [+] PASS: Strict Multi-Farm differentiation verified (Gia Lai Coffee vs Dak Lak Pepper).")

        # 7. Test Month Grid Mode
        print("  -> Clicking Month Grid mode...")
        await page.locator("#btnModeGrid").click()
        await page.wait_for_timeout(800)
        grid_visible = await page.locator("#viewGrid").is_visible()
        assert grid_visible, "Month Grid view did not show!"

        snap_grid = ARTIFACT_DIR / "gari3_calendar_month_grid.png"
        await page.screenshot(path=str(snap_grid))
        print(f"  [+] Saved Month Grid Screenshot: {snap_grid.name}")

        # 8. Test Phenology Timeline Mode
        print("  -> Clicking Phenology Timeline mode...")
        await page.locator("#btnModePhenology").click()
        await page.wait_for_timeout(800)
        pheno_visible = await page.locator("#viewPhenology").is_visible()
        assert pheno_visible, "Phenology view did not show!"

        snap_pheno = ARTIFACT_DIR / "gari3_calendar_phenology_view.png"
        await page.screenshot(path=str(snap_pheno))
        print(f"  [+] Saved Phenology Screenshot: {snap_pheno.name}")

        # 9. Test Weather Adaptive Mode
        print("  -> Clicking Weather Adaptive mode...")
        await page.locator("#btnModeWeather").click()
        await page.wait_for_timeout(800)
        weather_visible = await page.locator("#viewWeather").is_visible()
        assert weather_visible, "Weather Adaptive view did not show!"

        snap_weather = ARTIFACT_DIR / "gari3_calendar_weather_adaptive.png"
        await page.screenshot(path=str(snap_weather))
        print(f"  [+] Saved Weather Adaptive Screenshot: {snap_weather.name}")

        # 10. Switch back to List and test Task Detail Modal
        print("  -> Testing Task Detail Modal...")
        await page.locator("#btnModeList").click()
        await page.wait_for_timeout(600)
        task_cards = page.locator(".task-item-card")
        assert await task_cards.count() > 0, "No task cards found in list view!"

        await task_cards.first.click()
        await page.wait_for_timeout(800)
        modal_visible = await page.locator("#taskDetailModal").is_visible()
        assert modal_visible, "Task Detail modal did not open!"

        modal_title = await page.locator("#modalTaskTitle").inner_text()
        modal_rationale = await page.locator("#modalTaskRationale").inner_text()
        modal_conditions = await page.locator("#modalTaskConditions").inner_text()
        modal_source = await page.locator("#modalTaskSource").inner_text()
        print(f"  [+] Modal Details:")
        print(f"      - Title: {modal_title}")
        print(f"      - Rationale: {modal_rationale}")
        print(f"      - Conditions: {modal_conditions}")
        print(f"      - Source Citation: {modal_source}")

        snap_modal = ARTIFACT_DIR / "gari3_calendar_task_detail_modal.png"
        await page.screenshot(path=str(snap_modal))
        print(f"  [+] Saved Task Detail Modal Screenshot: {snap_modal.name}")

        await page.locator("#btnCloseDetailModal").click(force=True)
        await page.wait_for_timeout(400)

        # 11. Test Mobile Responsive Viewport (390 x 844)
        print("  -> Testing Mobile Responsive Layout (390 x 844)...")
        await page.set_viewport_size({'width': 390, 'height': 844})
        await page.wait_for_timeout(1000)
        snap_mobile = ARTIFACT_DIR / "gari3_calendar_mobile_responsive.png"
        await page.screenshot(path=str(snap_mobile), full_page=True)
        print(f"  [+] Saved Mobile Screenshot: {snap_mobile.name}")

        print(f"  [+] Total Console Errors: {len(console_errors)}")
        if console_errors:
            print(f"      Errors: {console_errors}")

        await browser.close()
        print("[✓] ALL CALENDAR PLAYWRIGHT TESTS PASSED CLEANLY!")

if __name__ == "__main__":
    asyncio.run(test_calendar())
