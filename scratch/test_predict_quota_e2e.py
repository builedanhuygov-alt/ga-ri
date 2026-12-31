"""
Playwright Test for frontend2/predict.html Quota & Retry
"""
import asyncio
import json
import os
import sys
from playwright.async_api import async_playwright

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import gari_auth
import gari_quota

sys.stdout.reconfigure(encoding='utf-8')

LOCAL_BASE = "http://127.0.0.1:8000"
PREDICT_URL = f"{LOCAL_BASE}/frontend2/predict.html"

async def run_predict_test():
    print("Testing /frontend2/predict.html Quota & Retry...")
    test_user_id = 4
    token = gari_auth.create_session(user_id=test_user_id)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        await context.add_cookies([{
            "name": "gari_session",
            "value": token,
            "domain": "127.0.0.1",
            "path": "/"
        }])
        page = await context.new_page()

        # Normal load
        await page.goto(PREDICT_URL, wait_until="networkidle")
        await page.wait_for_timeout(1000)
        badge_text = await page.inner_text("#quotaBadgePill")
        print(f"Normal Predict Badge: '{badge_text}'")
        assert "Đang tải lượt..." not in badge_text, "Badge stuck at loading"

        # Refresh button click
        btn_refresh = await page.query_selector("#btnRefreshQuota")
        if btn_refresh:
            await btn_refresh.click()
            await page.wait_for_timeout(500)
            refreshed_text = await page.inner_text("#quotaBadgePill")
            print(f"Refreshed Badge: '{refreshed_text}'")
            assert "Đang tải lượt..." not in refreshed_text

        # Error state & retry button
        import re
        page_err = await context.new_page()
        should_fail = True
        async def handle_quota(route):
            if should_fail:
                await route.fulfill(status=503, content_type="application/json", body='{"success": false, "error": "SERVICE_UNAVAILABLE"}')
            else:
                await route.continue_()

        await page_err.route(re.compile(r"/api/user/quota"), handle_quota)
        await page_err.goto(PREDICT_URL, wait_until="networkidle")
        await page_err.wait_for_timeout(1000)

        err_badge = await page_err.inner_text("#quotaBadgePill")
        print(f"Error Badge: '{err_badge}'")
        assert "Không thể tải lượt" in err_badge or "Lỗi" in err_badge

        # Prepare for retry to succeed
        should_fail = False

        # Click retry button
        btn_retry = await page_err.query_selector("#btnRetryQuota")
        assert btn_retry is not None, "Missing #btnRetryQuota"
        await btn_retry.click()
        await page_err.wait_for_timeout(1500)

        recovered_badge = await page_err.inner_text("#quotaBadgePill")
        print(f"Recovered Badge after Retry Click: '{recovered_badge}'")
        assert "Không thể tải lượt" not in recovered_badge, "Retry failed to recover badge"

        print("PASSED: /frontend2/predict.html Quota & Retry Button Verified!")
        await browser.close()

if __name__ == "__main__":
    asyncio.run(run_predict_test())
