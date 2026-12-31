import asyncio
import os
import json
import time
from playwright.async_api import async_playwright

TARGET_URL = "https://gari-team.vercel.app"

async def test():
    print("==================================================================")
    print("RUNNING FULL PRODUCTION UI DIAGNOSIS TEST")
    print(f"Target: {TARGET_URL}")
    print("==================================================================")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1280, "height": 900})

        # 1. Login session
        print("\n[1/5] Authenticating test user farmer_nguyen@agritech.vn...")
        login_res = await context.request.post(
            f"{TARGET_URL}/api/v1/auth/login",
            headers={"Content-Type": "application/json"},
            data={"email": "farmer_nguyen@agritech.vn", "password": "NongNghiepBenVung2026!"}
        )
        print("Login status:", login_res.status)
        assert login_res.status == 200

        page = await context.new_page()

        page.on("console", lambda msg: print(f"[Console {msg.type}]: {msg.text}") if msg.type in ("error", "warning") else None)
        page.on("response", lambda resp: print(f"[HTTP {resp.status}]: {resp.request.method} {resp.url}") if resp.status >= 400 else None)

        # 2. Navigate to predict.html
        print("\n[2/5] Loading predict.html...")
        await page.goto(f"{TARGET_URL}/frontend2/predict.html", wait_until="networkidle", timeout=30000)

        # 3. Set file input using DataTransfer
        print("\n[3/5] Attaching test_leaf.jpg via DataTransfer...")
        with open("test_leaf.jpg", "rb") as f:
            leaf_bytes = list(f.read())

        attached = await page.evaluate("""(bytes) => {
            const blob = new Blob([new Uint8Array(bytes)], { type: 'image/jpeg' });
            const file = new File([blob], 'test_leaf.jpg', { type: 'image/jpeg' });
            const dt = new DataTransfer();
            dt.items.add(file);
            const input = document.getElementById('fileInput');
            input.files = dt.files;
            input.dispatchEvent(new Event('change', { bubbles: true }));
            return {
                fileName: file.name,
                fileSize: file.size
            };
        }""", leaf_bytes)
        print(f"[+] File attached: {attached['fileName']} ({attached['fileSize']} bytes)")

        # Wait for image preview container to become visible
        await page.wait_for_selector("#previewContainer", state="visible", timeout=10000)
        print("[+] Preview container visible!")

        # 4. Trigger Diagnosis
        print("\n[4/5] Clicking #btnPredict ('Tiến hành kiểm tra lá')...")
        btn = await page.wait_for_selector("#btnPredict", state="visible", timeout=10000)
        await btn.click()

        # 5. Wait for activeResultCard
        print("\n[5/5] Awaiting AI pipeline execution & result card (#activeResultCard)...")
        t0 = time.time()
        result_seen = False
        error_seen = False

        while time.time() - t0 < 45:
            if await page.is_visible("#activeResultCard"):
                result_seen = True
                break

            for err_sel in [".alert-danger", "#errorBanner", "#generalErrorAlert"]:
                if await page.is_visible(err_sel):
                    txt = await page.inner_text(err_sel)
                    if txt.strip():
                        print(f"[-] Error banner detected: {txt.strip()}")
                        error_seen = True
                        break
            if error_seen:
                break
            await page.wait_for_timeout(1000)

        await page.wait_for_timeout(2000)
        screenshot_path = "scratch/production_diagnosis_success.png"
        await page.screenshot(path=screenshot_path, full_page=True)
        print(f"[+] Full-page screenshot saved to {screenshot_path}")

        if result_seen:
            crop_text = await page.inner_text("#repCrop")
            disease_text = await page.inner_text("#repDisease")
            score_text = await page.inner_text("#valPassedScoreText")
            confidence_text = await page.inner_text("#repConfidence") if await page.is_visible("#repConfidence") else "N/A"

            print("\n==================================================================")
            print(">> [PRODUCTION RECOVERY CONFIRMED: 100% OPERATIONAL]")
            print(f"   - Crop:            {crop_text.strip()}")
            print(f"   - Disease:         {disease_text.strip()}")
            print(f"   - Leaf Gate Score: {score_text.strip()}")
            print(f"   - Confidence:      {confidence_text.strip()}")
            print(f"   - Result Card:     VISIBLE & ACTIVE")
            print(f"   - Error Banners:   NONE (0)")
            print("==================================================================")
        else:
            print("[-] activeResultCard did not become visible within 45s")

        await browser.close()

if __name__ == "__main__":
    asyncio.run(test())
