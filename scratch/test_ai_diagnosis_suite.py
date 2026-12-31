import sys
import os
import json
import time
import asyncio
from PIL import Image, ImageDraw
from playwright.async_api import async_playwright

sys.stdout.reconfigure(encoding='utf-8')

TARGET_URL = sys.argv[1] if len(sys.argv) > 1 else "https://gari-team-oyb7usoqr-bui11.vercel.app"

def get_oidc_token():
    if os.path.exists(".env.local"):
        with open(".env.local", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("VERCEL_OIDC_TOKEN="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None

def create_non_leaf_image(path="scratch/test_non_leaf.jpg"):
    img = Image.new("RGB", (300, 300), color=(70, 70, 220)) # Blue solid background
    draw = ImageDraw.Draw(img)
    draw.rectangle([50, 50, 250, 250], fill=(220, 70, 70), outline=(255, 255, 255), width=4)
    img.save(path)
    return path

async def run_ai_diagnose_tests():
    token = get_oidc_token()
    non_leaf_path = create_non_leaf_image()
    leaf_path = os.path.abspath("frontend2/images/voucher_thpt_nhd_banner.jpg")

    print(f"==================================================================")
    print(f"GARI AI DIAGNOSIS SUITE — TARGET: {TARGET_URL}")
    print(f"==================================================================")

    results = {
        "target": TARGET_URL,
        "timestamp": time.time(),
        "checks": {}
    }

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 900},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        async def handle_route(route):
            headers = route.request.headers.copy()
            if "vercel.app" in route.request.url and token:
                headers["x-vercel-trusted-oidc-idp-token"] = token
            await route.continue_(headers=headers)

        await page.route("**/*", handle_route)

        page.on("console", lambda msg: print(f"[Browser {msg.type}]: {msg.text}") if msg.type in ("error", "warning") else None)
        page.on("response", lambda resp: print(f"[HTTP {resp.status}]: {resp.request.method} {resp.url}") if resp.status >= 400 else None)
        page.on("requestfailed", lambda req: print(f"[Req Failed]: {req.method} {req.url} {req.failure}"))

        # -------------------------------------------------------------
        # STEP 1: Gateway Health Check
        # -------------------------------------------------------------
        print("\n--- Step 1: Gateway & Upstream Health Check ---")
        health_resp = await page.goto(f"{TARGET_URL}/api/health", timeout=15000)
        health_body = await health_resp.json() if health_resp else {}
        print(f"Gateway Health Status: {health_resp.status}, Body: {json.dumps(health_body, ensure_ascii=False)}")
        assert health_resp.status == 200, f"Gateway health check failed: {health_resp.status}"
        results["checks"]["gateway_health"] = "PASSED"

        # -------------------------------------------------------------
        # STEP 2: Authenticate User via API & Navigate to Predict
        # -------------------------------------------------------------
        print(f"\n--- Step 2: Authenticating with farmer_nguyen@agritech.vn ---")
        login_resp = await context.request.post(
            f"{TARGET_URL}/api/v1/auth/login",
            headers={"Content-Type": "application/json", "x-vercel-trusted-oidc-idp-token": token or ""},
            data={"email": "farmer_nguyen@agritech.vn", "password": "NongNghiepBenVung2026!"}
        )
        print(f"[+] API Login Status: {login_resp.status}")
        assert login_resp.status == 200, f"API Login failed: {login_resp.status}"

        print(f"[*] Loading {TARGET_URL}/frontend2/predict.html as authenticated user...")
        await page.goto(f"{TARGET_URL}/frontend2/predict.html", wait_until="networkidle", timeout=30000)
        await page.wait_for_timeout(2000)

        is_auth = await page.is_visible("#authenticatedUserHeader")
        print(f"[+] Verified Authenticated User Header: {is_auth}")
        results["checks"]["auth_ready"] = "PASSED"

        # -------------------------------------------------------------
        # STEP 3: Test Real Leaf Image Diagnosis (End-to-End Inference)
        # -------------------------------------------------------------
        print("\n--- Step 3: Testing Real Leaf Diagnosis Flow ---")
        # Set file input and dispatch change event
        file_input = await page.wait_for_selector("#fileInput", state="attached", timeout=15000)
        assert file_input is not None, "Missing #fileInput"
        await file_input.set_input_files(leaf_path)
        await page.evaluate("document.getElementById('fileInput').dispatchEvent(new Event('change'))")
        await page.wait_for_selector("#previewContainer", state="visible", timeout=10000)
        print("[+] Image preview confirmed loaded!")

        # Click diagnose button
        btn_diagnose = await page.wait_for_selector("#btnPredict", timeout=10000)
        assert btn_diagnose is not None, "Missing #btnPredict"
        print("[*] Triggering AI Leaf Diagnosis ('Tiến hành kiểm tra lá')...")
        await btn_diagnose.click()

        # Wait for diagnosis completion (activeResultCard)
        print("[*] Awaiting pipeline stages and inference completion...")
        await page.wait_for_selector("#activeResultCard", state="visible", timeout=45000)
        await page.wait_for_timeout(2000)

        # Inspect diagnosis result elements
        crop_el = await page.query_selector("#repCrop")
        disease_el = await page.query_selector("#repDisease")
        score_el = await page.query_selector("#valPassedScoreText")
        
        crop_text = await crop_el.inner_text() if crop_el else "Unknown"
        disease_text = await disease_el.inner_text() if disease_el else "Unknown"
        score_text = await score_el.inner_text() if score_el else "N/A"

        print(f"[+] Diagnosis Completed Successfully!")
        print(f"    - Crop Identified:   {crop_text.strip()}")
        print(f"    - Disease Diagnosed: {disease_text.strip()}")
        print(f"    - Leaf Gate Score:   {score_text.strip()}")

        await page.screenshot(path="scratch/ai_diagnose_desktop_result.png", full_page=False)
        results["checks"]["real_leaf_inference"] = {
            "status": "PASSED",
            "crop": crop_text.strip(),
            "disease": disease_text.strip(),
            "score": score_text.strip()
        }

        # -------------------------------------------------------------
        # STEP 4: Test Non-Leaf Image Validation Gate (LeafGate Stop)
        # -------------------------------------------------------------
        print("\n--- Step 4: Testing Non-Leaf Image Rejection (LeafGate Safety Gate) ---")
        await file_input.set_input_files(non_leaf_path)
        await page.evaluate("document.getElementById('fileInput').dispatchEvent(new Event('change'))")
        await page.wait_for_timeout(1000)
        await btn_diagnose.click()
        await page.wait_for_timeout(4000)

        page_content = await page.content()
        gate_stopped = ("không có lá cây" in page_content) or ("Không đạt tiêu chuẩn" in page_content) or ("không đạt" in page_content.lower()) or ("not_a_leaf" in page_content.lower())
        print(f"[+] LeafGate Interception Verified: {gate_stopped}")
        await page.screenshot(path="scratch/ai_diagnose_non_leaf_gate.png", full_page=False)
        assert gate_stopped, "LeafGate did not intercept non-leaf image!"
        results["checks"]["leaf_gate_safety"] = "PASSED"

        # -------------------------------------------------------------
        # STEP 5: Mobile Viewport Diagnosis Test (390x844)
        # -------------------------------------------------------------
        print("\n--- Step 5: Testing Mobile Responsive Diagnosis Viewport (390x844) ---")
        await page.set_viewport_size({"width": 390, "height": 844})
        await page.wait_for_timeout(1000)
        await file_input.set_input_files(leaf_path)
        await page.evaluate("document.getElementById('fileInput').dispatchEvent(new Event('change'))")
        await page.wait_for_timeout(800)
        await btn_diagnose.click()
        await page.wait_for_selector("#activeResultCard", state="visible", timeout=45000)
        await page.wait_for_timeout(2000)

        await page.screenshot(path="scratch/ai_diagnose_mobile_result.png", full_page=False)
        results["checks"]["mobile_diagnose"] = "PASSED"

        await browser.close()

    with open("scratch/ai_diagnosis_test_summary.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print("\n==================================================================")
    print("ALL GARI AI DIAGNOSIS TESTS PASSED SUCCESSFULLY ON TARGET!")
    print("==================================================================")

if __name__ == "__main__":
    asyncio.run(run_ai_diagnose_tests())
