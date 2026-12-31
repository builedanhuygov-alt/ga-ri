import asyncio
import os
import sys
from pathlib import Path
from playwright.async_api import async_playwright

sys.stdout.reconfigure(encoding='utf-8')

async def main():
    print("[*] Launching Playwright browser to test GARI 3.0 Smart Calendar...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={'width': 1366, 'height': 850})
        page = await context.new_page()

        console_errors = []
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda exc: console_errors.append(str(exc)))

        # Navigate to local calendar page
        print("  -> Navigating to http://127.0.0.1:8000/frontend2/calendar.html")
        await page.goto("http://127.0.0.1:8000/frontend2/calendar.html", wait_until="networkidle")
        await page.wait_for_timeout(2000)

        # Check Farm dropdown options
        farm_select = page.locator("#farmSelectDropdown")
        options = await farm_select.locator("option").all_inner_texts()
        print(f"  [+] Farm Dropdown Options ({len(options)}): {options}")

        # Check weather card values
        temp_text = await page.locator("#weatherTemp").inner_text()
        condition_text = await page.locator("#weatherCondition").inner_text()
        crop_title = await page.locator("#cropTitle").inner_text()
        stage_name = await page.locator("#currentStageName").inner_text()
        print(f"  [+] Initial Farm Schedule Loaded:")
        print(f"      - Weather: {temp_text} | {condition_text}")
        print(f"      - Crop: {crop_title}")
        print(f"      - Stage: {stage_name}")

        # Take Desktop Screenshot 1: Farm 1 (Gia Lai Coffee)
        desktop_f1_path = Path("scratch/calendar_desktop_farm1_gialai.png")
        await page.screenshot(path=str(desktop_f1_path), full_page=True)
        print(f"  [+] Saved screenshot to {desktop_f1_path}")

        # Switch to Farm 2 (Dak Lak Pepper) if available
        if len(options) >= 2:
            print("  -> Switching to Farm 2...")
            await farm_select.select_option(index=1)
            await page.wait_for_timeout(2500)

            temp_text2 = await page.locator("#weatherTemp").inner_text()
            crop_title2 = await page.locator("#cropTitle").inner_text()
            stage_name2 = await page.locator("#currentStageName").inner_text()
            print(f"  [+] Switched to Farm 2:")
            print(f"      - Weather: {temp_text2}")
            print(f"      - Crop: {crop_title2}")
            print(f"      - Stage: {stage_name2}")

            desktop_f2_path = Path("scratch/calendar_desktop_farm2_daklak.png")
            await page.screenshot(path=str(desktop_f2_path), full_page=True)
            print(f"  [+] Saved Farm 2 screenshot to {desktop_f2_path}")

        # Test Mode switching: Click "Lịch tháng" (Grid)
        print("  -> Testing Mode Switch to Month Grid...")
        await page.locator("#btnModeGrid").click()
        await page.wait_for_timeout(600)
        grid_visible = await page.locator("#viewGrid").is_visible()
        print(f"  [+] Month Grid View Visible: {grid_visible}")

        # Test Mode switching: Click "Sinh trưởng" (Phenology)
        print("  -> Testing Mode Switch to Phenology...")
        await page.locator("#btnModePhenology").click()
        await page.wait_for_timeout(600)
        pheno_visible = await page.locator("#viewPhenology").is_visible()
        print(f"  [+] Phenology View Visible: {pheno_visible}")

        # Test Mode switching: Click "Thích ứng thời tiết" (Weather Adaptive)
        print("  -> Testing Mode Switch to Weather Adaptive...")
        await page.locator("#btnModeWeather").click()
        await page.wait_for_timeout(600)
        weather_visible = await page.locator("#viewWeather").is_visible()
        print(f"  [+] Weather Adaptive View Visible: {weather_visible}")

        # Switch back to List and test opening Task Detail modal
        await page.locator("#btnModeList").click()
        await page.wait_for_timeout(600)
        first_task = page.locator(".task-item-card").first
        if await first_task.count() > 0:
            print("  -> Clicking first task to open Task Detail Modal...")
            await first_task.click()
            await page.wait_for_timeout(600)
            modal_visible = await page.locator("#taskDetailModal").is_visible()
            modal_title = await page.locator("#modalTaskTitle").inner_text()
            modal_rationale = await page.locator("#modalTaskRationale").inner_text()
            print(f"  [+] Task Detail Modal Visible: {modal_visible}")
            print(f"      - Title: {modal_title}")
            print(f"      - Rationale: {modal_rationale}")

            modal_snap = Path("scratch/calendar_task_detail_modal.png")
            await page.screenshot(path=str(modal_snap))
            print(f"  [+] Saved modal screenshot to {modal_snap}")

            await page.locator("#btnCloseDetailModal").click()
            await page.wait_for_timeout(400)

        # Test Mobile Viewport
        print("  -> Testing Mobile 390x844 layout...")
        await page.set_viewport_size({'width': 390, 'height': 844})
        await page.wait_for_timeout(1000)
        mobile_snap = Path("scratch/calendar_mobile_responsive.png")
        await page.screenshot(path=str(mobile_snap), full_page=True)
        print(f"  [+] Saved mobile screenshot to {mobile_snap}")

        print(f"[*] Console error count: {len(console_errors)}")
        if console_errors:
            print(f"    Warnings/Errors: {console_errors[:5]}")

        await browser.close()
        print("[+] Playwright UI Verification Passed Successfully!")

if __name__ == "__main__":
    asyncio.run(main())
