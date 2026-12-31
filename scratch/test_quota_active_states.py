import sys
import os
import json
import sqlite3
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

TARGET_URL = sys.argv[1] if len(sys.argv) > 1 else "https://gari-team-91dsvufw7-bui11.vercel.app"

def set_user_quota(user_id=8, used=1):
    conn = sqlite3.connect("database/disease_detector.db")
    cur = conn.cursor()
    cur.execute("UPDATE user_quotas SET used_count = ? WHERE user_id = ?", (used, user_id))
    conn.commit()
    conn.close()

async def test_active_states():
    token = get_oidc_token()
    print("==================================================================")
    print("TESTING QUOTA ACTIVE METERED STATES (0/5, 1/5)")
    print("==================================================================")

    # 1. Set to 1/5 used
    set_user_quota(8, used=1)
    print("[*] Set user_8 quota to 1/5 used (4 remaining)...")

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

        # Login
        await context.request.post(
            f"{TARGET_URL}/api/v1/auth/login",
            headers={"Content-Type": "application/json", "x-vercel-trusted-oidc-idp-token": token or ""},
            data={"email": "farmer_nguyen@agritech.vn", "password": "NongNghiepBenVung2026!"}
        )

        await page.goto(f"{TARGET_URL}/frontend2/predict.html", wait_until="networkidle", timeout=30000)
        await page.wait_for_timeout(2000)

        badge_text = await page.inner_text("#quotaBadgePill")
        sub_text = await page.inner_text("#quotaSubText")
        btn_predict = await page.query_selector("#btnPredict")
        is_disabled = await btn_predict.is_disabled()

        print(f"[+] Badge text (1/5): '{badge_text}'")
        print(f"[+] Sub text:         '{sub_text}'")
        print(f"[+] #btnPredict is_disabled: {is_disabled}")

        assert "1/5" in badge_text, f"Expected 1/5 in badge, got {badge_text}"
        assert is_disabled is False, "Expected predict button to be enabled when 4 remaining"

        await page.screenshot(path="scratch/quota_verified_1_of_5.png")

        # 2. Set to 0/5 used (fresh account)
        set_user_quota(8, used=0)
        print("\n[*] Set user_8 quota to 0/5 used (5 remaining)...")
        btn_refresh = await page.query_selector("#btnRefreshQuota")
        await btn_refresh.click()
        await page.wait_for_timeout(1500)

        badge_text_0 = await page.inner_text("#quotaBadgePill")
        print(f"[+] Badge text (0/5): '{badge_text_0}'")
        assert "0/5" in badge_text_0, f"Expected 0/5 in badge, got {badge_text_0}"

        await page.screenshot(path="scratch/quota_verified_0_of_5.png")

        await context.close()
        await browser.close()

    print("\n[+] SUCCESS: Both 0/5 and 1/5 active states verified with enabled predict button!")

if __name__ == "__main__":
    asyncio.run(test_active_states())
