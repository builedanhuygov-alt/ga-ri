import asyncio
import os
from playwright.async_api import async_playwright

async def test():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()

        # Step 1: Login via context.request to establish session cookie
        login_resp = await context.request.post(
            "https://gari-team.vercel.app/api/v1/auth/login",
            headers={"Content-Type": "application/json"},
            data={"email": "farmer_nguyen@agritech.vn", "password": "NongNghiepBenVung2026!"}
        )
        print("Login status:", login_resp.status)
        assert login_resp.status == 200, f"Login failed: {login_resp.status}"

        page = await context.new_page()
        page.on("console", lambda msg: print(f"[Console {msg.type}]: {msg.text}") if msg.type in ("error", "warning") else None)
        page.on("response", lambda resp: print(f"[HTTP {resp.status}]: {resp.request.method} {resp.url}") if resp.status >= 400 else None)

        print("Navigating to predict.html...")
        await page.goto("https://gari-team.vercel.app/frontend2/predict.html", wait_until="networkidle", timeout=30000)

        # Upload leaf
        print("Uploading test_leaf.jpg...")
        file_input = await page.wait_for_selector("#fileInput", state="attached", timeout=15000)
        await file_input.set_input_files(os.path.abspath("test_leaf.jpg"))
        await page.evaluate("document.getElementById('fileInput').dispatchEvent(new Event('change'))")
        
        # Wait for previewContainer to be visible
        await page.wait_for_selector("#previewContainer", state="visible", timeout=10000)
        print("[+] Image preview confirmed visible!")

        # Trigger predict
        print("Clicking #btnPredict...")
        btn = await page.wait_for_selector("#btnPredict", state="visible", timeout=10000)
        await btn.click()

        # Wait for activeResultCard
        print("Waiting for #activeResultCard...")
        await page.wait_for_selector("#activeResultCard", state="visible", timeout=45000)

        crop_text = await page.inner_text("#repCrop")
        disease_text = await page.inner_text("#repDisease")
        score_text = await page.inner_text("#valPassedScoreText")
        print("\n==================================================================")
        print(">> [SUCCESS! PRODUCTION UI DIAGNOSIS CONFIRMED]")
        print("   - Crop:    ", crop_text.strip())
        print("   - Disease: ", disease_text.strip())
        print("   - Score:   ", score_text.strip())
        print("==================================================================")

        await page.screenshot(path="scratch/production_diagnosis_success.png")
        print("[+] Screenshot saved to scratch/production_diagnosis_success.png")

        await browser.close()

if __name__ == "__main__":
    asyncio.run(test())
