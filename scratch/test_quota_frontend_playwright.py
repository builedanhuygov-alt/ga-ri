import sys
import os
import json
import asyncio
from playwright.async_api import async_playwright

sys.stdout.reconfigure(encoding='utf-8')

def get_oidc_token():
    if os.path.exists(".env.local"):
        with open(".env.local", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("VERCEL_OIDC_TOKEN="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None

TARGET_URL = sys.argv[1] if len(sys.argv) > 1 else "https://gari-team-ghmogzx3n-bui11.vercel.app"

async def test_quota():
    token = get_oidc_token()
    print(f"==================================================================")
    print(f"TESTING QUOTA SYSTEM WITH PLAYWRIGHT ON: {TARGET_URL}")
    print(f"==================================================================")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 900},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        )
        page = await context.new_page()

        async def handle_route(route):
            headers = route.request.headers.copy()
            if "vercel.app" in route.request.url and token:
                headers["x-vercel-trusted-oidc-idp-token"] = token
            await route.continue_(headers=headers)

        await page.route("**/*", handle_route)

        page.on("console", lambda m: print(f"[Console {m.type}]: {m.text}") if m.type in ("error", "warning") else None)
        page.on("response", lambda resp: print(f"[HTTP {resp.status}]: {resp.request.method} {resp.url}") if resp.status >= 400 else None)

        # -------------------------------------------------------------
        # TEST 1: Check Quota as Logged-in User
        # -------------------------------------------------------------
        print("\n--- Test 1: Log in and inspect Quota Bar on /frontend2/predict.html ---")
        login_resp = await context.request.post(
            f"{TARGET_URL}/api/v1/auth/login",
            headers={"Content-Type": "application/json", "x-vercel-trusted-oidc-idp-token": token or ""},
            data={"email": "farmer_nguyen@agritech.vn", "password": "NongNghiepBenVung2026!"}
        )
        print(f"Login status: {login_resp.status}")
        assert login_resp.status == 200, "Login failed"

        await page.goto(f"{TARGET_URL}/frontend2/predict.html", wait_until="networkidle", timeout=30000)
        await page.wait_for_timeout(2000)

        badge_text = await page.inner_text("#quotaBadgePill")
        sub_text = await page.inner_text("#quotaSubText")
        print(f"[+] Badge text: '{badge_text}'")
        print(f"[+] Sub text:   '{sub_text}'")

        assert "Đang tải lượt..." not in badge_text, f"FAIL: Badge is still stuck at 'Đang tải lượt...': {badge_text}"
        print("[+] PASS: Badge updated successfully, no longer stuck in loading!")

        # Check button state
        btn_predict = await page.query_selector("#btnPredict")
        is_disabled = await btn_predict.is_disabled()
        print(f"[+] #btnPredict disabled state: {is_disabled}")

        await page.screenshot(path="scratch/quota_verified_authenticated.png")

        # -------------------------------------------------------------
        # TEST 2: Refresh Quota Button
        # -------------------------------------------------------------
        print("\n--- Test 2: Triggering #btnRefreshQuota ---")
        btn_refresh = await page.query_selector("#btnRefreshQuota")
        assert btn_refresh is not None, "Missing #btnRefreshQuota"
        await btn_refresh.click()
        await page.wait_for_timeout(1500)
        new_badge_text = await page.inner_text("#quotaBadgePill")
        print(f"[+] Badge text after refresh click: '{new_badge_text}'")
        assert "Đang tải lượt..." not in new_badge_text

        # -------------------------------------------------------------
        # TEST 3: Test Error / Retry State (Simulate 503 on /api/user/quota)
        # -------------------------------------------------------------
        print("\n--- Test 3: Simulating API Error on /api/user/quota to verify Fail-Closed & Retry ---")
        async def mock_quota_fail(route):
            if "/api/user/quota" in route.request.url:
                await route.fulfill(status=503, content_type="application/json", body='{"success": false, "code": "BACKEND_UNAVAILABLE"}')
            else:
                await handle_route(route)

        page_err = await context.new_page()
        await page_err.route("**/*", mock_quota_fail)
        await page_err.goto(f"{TARGET_URL}/frontend2/predict.html", wait_until="networkidle", timeout=30000)
        await page_err.wait_for_timeout(2000)

        err_badge_text = await page_err.inner_text("#quotaBadgePill")
        err_sub_text = await page_err.inner_text("#quotaSubText")
        btn_retry = await page_err.query_selector("#btnRetryQuota")
        btn_pred_err = await page_err.query_selector("#btnPredict")
        is_pred_disabled = await btn_pred_err.is_disabled()

        print(f"[+] Error Badge text: '{err_badge_text}'")
        print(f"[+] Error Sub text:   '{err_sub_text}'")
        print(f"[+] Retry Button exists: {btn_retry is not None}")
        print(f"[+] #btnPredict Fail-Closed (disabled): {is_pred_disabled}")

        await page_err.screenshot(path="scratch/quota_verified_error_retry.png")

        assert "Không tải được hạn mức" in err_badge_text or "⚠️" in err_badge_text, f"Unexpected badge text: {err_badge_text}"
        assert btn_retry is not None, "Missing retry button on error"
        assert is_pred_disabled is True, "FAIL: Predict button must be disabled when quota fails (fail-closed)"

        print("[+] PASS: Error state displays clear alert, retry button, and strictly fails closed!")

        await context.close()
        await browser.close()

    print("\n==================================================================")
    print("ALL QUOTA COMPONENT TESTS PASSED!")
    print("==================================================================")

if __name__ == "__main__":
    asyncio.run(test_quota())
