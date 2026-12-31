import sys
import os
import json
import time
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

sys.stdout.reconfigure(encoding='utf-8')

TARGET_URL = "https://gari-team.vercel.app"
LEAF_PATH = os.path.abspath("test_leaf.jpg")

async def verify_prod_diagnosis():
    print("==================================================================")
    print(f"VERIFYING PRODUCTION UI DIAGNOSIS AT: {TARGET_URL}")
    print("==================================================================")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 900},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        page.on("console", lambda msg: print(f"[Browser {msg.type}]: {msg.text}") if msg.type in ("error", "warning") else None)
        page.on("response", lambda resp: print(f"[HTTP {resp.status}]: {resp.request.method} {resp.url}") if resp.status >= 400 else None)

        print("\n[1/5] Opening site and logging in via window.gariAuth...")
        await page.goto(f"{TARGET_URL}/login", wait_until="networkidle", timeout=30000)
        
        login_res = await page.evaluate("""
            async () => {
                if (window.gariAuth) {
                    return await window.gariAuth.login('farmer_nguyen@agritech.vn', 'NongNghiepBenVung2026!');
                }
                return { success: false, error: 'No gariAuth' };
            }
        """)
        print(f"[+] Client Auth Login Result: {json.dumps(login_res, default=str)}")

        print("\n[2/5] Navigating to predict page...")
        await page.goto(f"{TARGET_URL}/frontend2/predict.html", wait_until="networkidle", timeout=30000)
        await page.wait_for_timeout(2000)

        title = await page.title()
        print(f"[+] Page Title: {title}")

        # Check file input
        print("\n[3/5] Uploading real leaf image (test_leaf.jpg)...")
        file_input = await page.wait_for_selector("#fileInput", state="attached", timeout=15000)
        await file_input.set_input_files(LEAF_PATH)
        await page.evaluate("document.getElementById('fileInput').dispatchEvent(new Event('change'))")
        await page.wait_for_selector("#previewContainer", state="visible", timeout=10000)
        print("[+] Image preview confirmed visible!")

        # Select crop Tomato if available
        try:
            await page.select_option("#cropSelect", value="Tomato")
            print("[+] Selected crop: Tomato")
        except Exception:
            pass

        # Click predict button
        print("\n[4/5] Triggering diagnosis button (#btnPredict)...")
        btn_predict = await page.wait_for_selector("#btnPredict", state="visible", timeout=10000)
        await btn_predict.click()

        # Monitor processing steps and check for error banner
        print("\n[5/5] Awaiting diagnosis result card (#activeResultCard)...")
        t0 = time.time()
        
        result_card_seen = False
        error_banner_seen = False
        
        while time.time() - t0 < 45:
            if await page.is_visible("#activeResultCard"):
                result_card_seen = True
                break
            
            for err_sel in [".alert-danger", "#errorBanner", "#generalErrorAlert", ".toast-error"]:
                if await page.is_visible(err_sel):
                    err_txt = await page.inner_text(err_sel)
                    if err_txt.strip():
                        print(f"[-] Error banner appeared: {err_txt.strip()}")
                        error_banner_seen = True
                        break
            if error_banner_seen:
                break
            await page.wait_for_timeout(1000)

        await page.wait_for_timeout(2000)
        screenshot_path = "scratch/production_diagnosis_success.png"
        await page.screenshot(path=screenshot_path, full_page=True)
        print(f"[+] Full-page screenshot saved to: {screenshot_path}")

        if result_card_seen:
            crop_el = await page.query_selector("#repCrop")
            disease_el = await page.query_selector("#repDisease")
            score_el = await page.query_selector("#valPassedScoreText")
            
            crop_text = await crop_el.inner_text() if crop_el else "N/A"
            disease_text = await disease_el.inner_text() if disease_el else "N/A"
            score_text = await score_el.inner_text() if score_el else "N/A"

            print("\n==================================================================")
            print(">> [PRODUCTION VERIFICATION: SUCCESS]")
            print(f"   - Crop:            {crop_text.strip()}")
            print(f"   - Disease:         {disease_text.strip()}")
            print(f"   - Gate Score:      {score_text.strip()}")
            print(f"   - Result Card:     Visible and active")
            print(f"   - Error Banners:   None (0)")
            print("==================================================================")
        else:
            print("\n[-] Result card did not appear within 45 seconds.")
            body_text = await page.inner_text("body")
            print("Page excerpt:\n", body_text[:600])

        await browser.close()

if __name__ == "__main__":
    asyncio.run(verify_prod_diagnosis())
