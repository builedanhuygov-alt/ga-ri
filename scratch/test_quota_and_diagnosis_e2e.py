"""
GARI — Comprehensive Automated Incident Verification Suite
Tests:
- Phase H Quota: Tests 1 - 6
- Phase H Diagnosis: Tests 7 - 15

Runs with Playwright in headless Chromium using real browser DOM & network interceptor.
"""

import asyncio
import http.server
import json
import os
import socketserver
import sys
import threading
import time
from pathlib import Path
from playwright.async_api import async_playwright

sys.stdout.reconfigure(encoding='utf-8')

ROOT_DIR = Path(__file__).resolve().parent.parent
PORT = 8123

class QuietHTTPHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT_DIR), **kwargs)
    def translate_path(self, path):
        # Emulate vercel.json rewrite: /static/frontend2/(.*) -> /frontend2/$1
        if path.startswith("/static/frontend2/"):
            path = path.replace("/static/frontend2/", "/frontend2/", 1)
        return super().translate_path(path)
    def log_message(self, format, *args):
        pass

def start_local_server():
    server = socketserver.TCPServer(("127.0.0.1", PORT), QuietHTTPHandler)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    return server

async def run_test_suite():
    print("==================================================================")
    print(">> GARI AUTOMATED INCIDENT VERIFICATION SUITE (TESTS 1 - 15)")
    print("==================================================================")

    server = start_local_server()
    base_url = f"http://127.0.0.1:{PORT}"
    predict_url = f"{base_url}/frontend2/predict.html"

    passed = 0
    total = 0

    def assert_test(cond, desc):
        nonlocal passed, total
        total += 1
        if cond:
            print(f"[PASS] {desc}")
            passed += 1
        else:
            print(f"[FAIL] {desc}")

    test_img_path = ROOT_DIR / "scratch" / "test_leaf_sample.jpg"
    if not test_img_path.exists():
        from PIL import Image
        Image.new("RGB", (300, 300), color=(34, 139, 34)).save(test_img_path)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1280, "height": 900})

        # =============================================================
        # QUOTA TESTS (1 - 6)
        # =============================================================

        # Test 1: Quota endpoint success
        page = await context.new_page()
        async def handle_quota_success(route):
            if "/api/user/quota" in route.request.url:
                await route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({
                        "success": True,
                        "quota": {
                            "quota_limit": 5,
                            "used_count": 2,
                            "remaining": 3,
                            "is_vip": False,
                            "resets_in_human": "24 giờ"
                        }
                    })
                )
            elif "/api/plant/supported-crops" in route.request.url:
                await route.fulfill(status=200, content_type="application/json", body='{"crops": []}')
            else:
                await route.continue_()

        await page.route("**/api/**", handle_quota_success)
        await page.goto(predict_url, wait_until="networkidle")
        await page.wait_for_timeout(1000)

        badge_text = await page.inner_text("#quotaBadgePill")
        assert_test("2/5" in badge_text or "3" in badge_text, f"Test 1: Quota success displays valid count: '{badge_text}'")
        await page.close()

        # Test 2: Quota endpoint unavailable
        page = await context.new_page()
        async def handle_quota_unavailable(route):
            if "/api/user/quota" in route.request.url:
                await route.fulfill(
                    status=503,
                    content_type="application/json",
                    body=json.dumps({
                        "success": False,
                        "code": "QUOTA_SERVICE_UNAVAILABLE",
                        "detail": "Máy chủ quản lý hạn ngạch hiện chưa sẵn sàng hoặc đang bảo trì."
                    })
                )
            elif "/api/plant/supported-crops" in route.request.url:
                await route.fulfill(status=200, content_type="application/json", body='{"crops": []}')
            else:
                await route.continue_()

        await page.route("**/api/**", handle_quota_unavailable)
        await page.goto(predict_url, wait_until="networkidle")
        await page.wait_for_timeout(1000)

        badge_text = await page.inner_text("#quotaBadgePill")
        sub_text = await page.inner_text("#quotaSubText")
        retry_btn = await page.query_selector("#btnRetryQuota")

        assert_test("Không thể tải lượt phân loại" in badge_text, f"Test 2.1: Quota unavailable shows alert badge: '{badge_text}'")
        assert_test("Lỗi kết nối máy chủ hạn ngạch" in sub_text, f"Test 2.2: Quota unavailable shows Vietnamese subtext: '{sub_text}'")
        assert_test(retry_btn is not None, "Test 2.3: Retry button present on quota failure")

        # Test 3: Quota retry
        retry_called = False
        async def handle_retry_success(route):
            nonlocal retry_called
            if "/api/user/quota" in route.request.url:
                retry_called = True
                await route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({
                        "success": True,
                        "quota": {
                            "quota_limit": 5,
                            "used_count": 1,
                            "remaining": 4,
                            "is_vip": False
                        }
                    })
                )
            else:
                await route.continue_()

        await page.unroute("**/api/**")
        await page.route("**/api/**", handle_retry_success)
        await retry_btn.click()
        await page.wait_for_timeout(1000)

        badge_after_retry = await page.inner_text("#quotaBadgePill")
        assert_test(retry_called and ("1/5" in badge_after_retry or "4" in badge_after_retry), f"Test 3: Quota retry re-fetches and recovers UI: '{badge_after_retry}'")
        await page.close()

        # Test 4: Unexpected response schema
        page = await context.new_page()
        async def handle_quota_bad_schema(route):
            if "/api/user/quota" in route.request.url:
                await route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({"unexpected_field": True})
                )
            elif "/api/plant/supported-crops" in route.request.url:
                await route.fulfill(status=200, content_type="application/json", body='{"crops": []}')
            else:
                await route.continue_()

        await page.route("**/api/**", handle_quota_bad_schema)
        await page.goto(predict_url, wait_until="networkidle")
        await page.wait_for_timeout(1000)

        badge_text = await page.inner_text("#quotaBadgePill")
        assert_test("Không thể tải lượt phân loại" in badge_text, f"Test 4: Bad response schema safely caught: '{badge_text}'")
        await page.close()

        # Test 5: Authentication failure (401)
        page = await context.new_page()
        async def handle_quota_401(route):
            if "/api/user/quota" in route.request.url:
                await route.fulfill(status=401, content_type="application/json", body='{"detail": "Unauthorized"}')
            elif "/api/plant/supported-crops" in route.request.url:
                await route.fulfill(status=200, content_type="application/json", body='{"crops": []}')
            else:
                await route.continue_()

        await page.route("**/api/**", handle_quota_401)
        await page.goto(predict_url, wait_until="networkidle")
        await page.wait_for_timeout(1000)

        badge_text = await page.inner_text("#quotaBadgePill")
        btn_auth = await page.query_selector("#btnAuthQuota")
        assert_test("Yêu cầu đăng nhập" in badge_text, f"Test 5.1: 401 shows login prompt: '{badge_text}'")
        assert_test(btn_auth is not None, "Test 5.2: 401 renders login action button")
        await page.close()

        # Test 6: Quota exhausted (remaining: 0)
        page = await context.new_page()
        async def handle_quota_exhausted(route):
            if "/api/user/quota" in route.request.url:
                await route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({
                        "success": True,
                        "quota": {
                            "quota_limit": 5,
                            "used_count": 5,
                            "remaining": 0,
                            "is_vip": False,
                            "exhausted_message_vi": "Bạn đã sử dụng hết 5 lượt hôm nay."
                        }
                    })
                )
            elif "/api/plant/supported-crops" in route.request.url:
                await route.fulfill(status=200, content_type="application/json", body='{"crops": []}')
            else:
                await route.continue_()

        await page.route("**/api/**", handle_quota_exhausted)
        await page.goto(predict_url, wait_until="networkidle")
        await page.wait_for_timeout(1000)

        badge_text = await page.inner_text("#quotaBadgePill")
        exh_card = await page.query_selector("#quotaExhaustedCard")
        is_exh_visible = await exh_card.is_visible() if exh_card else False

        file_input = await page.query_selector("#fileInput")
        await file_input.set_input_files(str(test_img_path))
        await page.wait_for_timeout(500)

        btn_predict = await page.query_selector("#btnPredict")
        is_disabled = await btn_predict.is_disabled()

        assert_test("Hết lượt" in badge_text, f"Test 6.1: Exhausted quota shows 'Hết lượt': '{badge_text}'")
        assert_test(is_exh_visible is True, "Test 6.2: Exhausted card visible")
        assert_test(is_disabled is True, "Test 6.3: Predict button remains disabled when quota is confirmed exhausted")
        await page.close()

        # =============================================================
        # DIAGNOSIS TESTS (7 - 15)
        # =============================================================

        # Test 7 & 8: Button disabled without image, enabled with image
        page = await context.new_page()
        async def handle_api(route):
            if "/api/user/quota" in route.request.url:
                await route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({
                        "success": True,
                        "quota": { "quota_limit": 5, "used_count": 0, "remaining": 5, "is_vip": False }
                    })
                )
            elif "/api/plant/supported-crops" in route.request.url:
                await route.fulfill(status=200, content_type="application/json", body='{"crops": []}')
            else:
                await route.continue_()

        await page.route("**/api/**", handle_api)
        await page.goto(predict_url, wait_until="networkidle")
        await page.wait_for_timeout(500)

        btn = await page.query_selector("#btnPredict")
        is_disabled_init = await btn.is_disabled()
        assert_test(is_disabled_init is True, "Test 8: Button disabled without an image")

        file_input = await page.query_selector("#fileInput")
        await file_input.set_input_files(str(test_img_path))
        await page.wait_for_timeout(500)

        is_disabled_with_img = await btn.is_disabled()
        assert_test(is_disabled_with_img is False, "Test 7: Button enabled with a valid image")

        btn_remove = await page.query_selector("#btnRemoveImg")
        await btn_remove.click()
        await page.wait_for_timeout(500)
        is_disabled_removed = await btn.is_disabled()
        assert_test(is_disabled_removed is True, "Test 8.2: Button returns to disabled state when image is removed")
        await page.close()

        # Test 9, 10, 11: Dispatch request, duplicate prevention, successful response
        page = await context.new_page()
        diag_requests = []
        async def handle_diag_flow(route):
            req = route.request
            if "/api/user/quota" in req.url:
                await route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({
                        "success": True,
                        "quota": { "quota_limit": 5, "used_count": 0, "remaining": 5, "is_vip": False }
                    })
                )
            elif "/api/plant/supported-crops" in req.url:
                await route.fulfill(status=200, content_type="application/json", body='{"crops": []}')
            elif "/api/plant/diagnose" in req.url:
                diag_requests.append({
                    "method": req.method,
                    "url": req.url
                })
                await asyncio.sleep(0.6)
                await route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({
                        "success": True,
                        "diagnosis_id": 9991,
                        "crop": "Tomato",
                        "crop_name_vi": "Cà chua",
                        "prediction": "Tomato Late Blight",
                        "disease_name_vi": "Bệnh mốc sương",
                        "confidence": 0.94,
                        "validation": { "status": "LEAF_VALID", "confidence": 0.98 },
                        "quota": { "quota_limit": 5, "used_count": 1, "remaining": 4, "is_vip": False }
                    })
                )
            else:
                await route.continue_()

        await page.route("**/api/**", handle_diag_flow)
        await page.goto(predict_url, wait_until="networkidle")

        file_input = await page.query_selector("#fileInput")
        await file_input.set_input_files(str(test_img_path))
        await page.wait_for_timeout(300)

        btn = await page.query_selector("#btnPredict")
        await btn.click()
        await page.wait_for_timeout(100)

        btn_text_inflight = await btn.inner_text()
        is_disabled_inflight = await btn.is_disabled()
        assert_test(is_disabled_inflight is True and "Đang xử lý" in btn_text_inflight, "Test 10: Duplicate submission prevention (button disabled with 'Đang xử lý...')")

        try:
            await btn.click(timeout=300, force=True)
        except:
            pass

        await page.wait_for_timeout(1000)
        assert_test(len(diag_requests) == 1, f"Test 9: Click dispatched exactly 1 diagnosis request (count={len(diag_requests)})")

        res_card = await page.query_selector("#activeResultCard")
        res_visible = await res_card.is_visible() if res_card else False
        rep_disease = await page.inner_text("#repDisease") if await page.query_selector("#repDisease") else ""

        assert_test(res_visible is True, "Test 11.1: Active result card visible on success")
        assert_test("Bệnh mốc sương" in rep_disease, f"Test 11.2: Prediction correctly rendered: '{rep_disease}'")
        await page.close()

        # Test 12: Invalid image response (Non-leaf gate)
        page = await context.new_page()
        async def handle_non_leaf(route):
            req = route.request
            if "/api/user/quota" in req.url:
                await route.fulfill(status=200, content_type="application/json", body='{"success": true, "quota": {"quota_limit": 5, "remaining": 5}}')
            elif "/api/plant/supported-crops" in req.url:
                await route.fulfill(status=200, content_type="application/json", body='{"crops": []}')
            elif "/api/plant/diagnose" in req.url:
                await route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({
                        "success": True,
                        "validation": {
                            "status": "NOT_A_LEAF",
                            "message_vi": "Ảnh chụp không phải là lá cây hoặc độ sắc nét chưa đạt."
                        }
                    })
                )
            else:
                await route.continue_()

        await page.route("**/api/**", handle_non_leaf)
        await page.goto(predict_url, wait_until="networkidle")

        file_input = await page.query_selector("#fileInput")
        await file_input.set_input_files(str(test_img_path))
        await page.wait_for_timeout(300)

        btn = await page.query_selector("#btnPredict")
        await btn.click()
        await page.wait_for_timeout(1000)

        fail_card = await page.query_selector("#leafValidationFailureCard")
        fail_visible = await fail_card.is_visible() if fail_card else False
        assert_test(fail_visible is True, "Test 12: Invalid image properly shows leaf validation failure card")
        await page.close()

        # Test 13: Backend offline (503 AI_INFERENCE_STANDBY)
        page = await context.new_page()
        async def handle_backend_offline(route):
            req = route.request
            if "/api/user/quota" in req.url:
                await route.fulfill(
                    status=503,
                    content_type="application/json",
                    body=json.dumps({
                        "success": False,
                        "code": "QUOTA_SERVICE_UNAVAILABLE",
                        "detail": "Máy chủ quản lý hạn ngạch hiện chưa sẵn sàng hoặc đang bảo trì."
                    })
                )
            elif "/api/plant/supported-crops" in req.url:
                await route.fulfill(status=200, content_type="application/json", body='{"crops": []}')
            elif "/api/plant/diagnose" in req.url:
                await route.fulfill(
                    status=503,
                    content_type="application/json",
                    body=json.dumps({
                        "success": False,
                        "code": "AI_INFERENCE_STANDBY",
                        "detail": "Dịch vụ phân tích hiện không khả dụng. Máy chủ chẩn đoán AI nông nghiệp đang trong trạng thái chờ hoặc đang nâng cấp mô hình. Vui lòng thử lại sau giây lát."
                    })
                )
            else:
                await route.continue_()

        await page.route("**/api/**", handle_backend_offline)
        await page.goto(predict_url, wait_until="networkidle")
        await page.wait_for_timeout(800)

        quota_badge = await page.inner_text("#quotaBadgePill")
        assert_test("Không thể tải lượt phân loại" in quota_badge, "Test 13.1: Backend offline reports quota error clearly")

        file_input = await page.query_selector("#fileInput")
        await file_input.set_input_files(str(test_img_path))
        await page.wait_for_timeout(500)

        btn = await page.query_selector("#btnPredict")
        is_disabled = await btn.is_disabled()
        assert_test(is_disabled is False, "Test 13.2: Button enabled for user despite quota service offline")

        await btn.click()
        await page.wait_for_timeout(1000)

        is_disabled_after = await btn.is_disabled()
        btn_text_after = await btn.inner_text()
        assert_test(is_disabled_after is False and "Tiến hành kiểm tra lá" in btn_text_after, "Test 13.3: Loading state cleanly reset in finally block")

        preview_img = await page.query_selector("#previewImg")
        img_src = await preview_img.get_attribute("src") if preview_img else ""
        assert_test(img_src.startswith("data:image"), "Test 13.4: Selected image is preserved after network error")
        await page.close()

        # Test 14: Request timeout
        page = await context.new_page()
        async def handle_timeout(route):
            req = route.request
            if "/api/user/quota" in req.url:
                await route.fulfill(status=200, content_type="application/json", body='{"success": true, "quota": {"quota_limit": 5, "remaining": 5}}')
            elif "/api/plant/supported-crops" in req.url:
                await route.fulfill(status=200, content_type="application/json", body='{"crops": []}')
            elif "/api/plant/diagnose" in req.url:
                await route.fulfill(
                    status=504,
                    content_type="application/json",
                    body=json.dumps({
                        "success": False,
                        "code": "AI_INFERENCE_TIMEOUT",
                        "detail": "Quá thời gian phản hồi từ máy chủ AI (Timeout). Bạn có thể nhấn Thử lại an toàn."
                    })
                )
            else:
                await route.continue_()

        await page.route("**/api/**", handle_timeout)
        await page.goto(predict_url, wait_until="networkidle")

        file_input = await page.query_selector("#fileInput")
        await file_input.set_input_files(str(test_img_path))
        await page.wait_for_timeout(300)

        btn = await page.query_selector("#btnPredict")
        await btn.click()
        await page.wait_for_timeout(1000)

        btn_text = await btn.inner_text()
        assert_test("Tiến hành kiểm tra lá" in btn_text, "Test 14: Timeout handled and button returned to actionable state")
        await page.close()

        # Test 15: Quota authorization rejection (429)
        page = await context.new_page()
        async def handle_rejection(route):
            req = route.request
            if "/api/user/quota" in req.url:
                await route.fulfill(status=200, content_type="application/json", body='{"success": true, "quota": {"quota_limit": 5, "remaining": 1}}')
            elif "/api/plant/supported-crops" in req.url:
                await route.fulfill(status=200, content_type="application/json", body='{"crops": []}')
            elif "/api/plant/diagnose" in req.url:
                await route.fulfill(
                    status=429,
                    content_type="application/json",
                    body=json.dumps({
                        "success": False,
                        "code": "QUOTA_EXHAUSTED",
                        "detail": "Bạn đã sử dụng hết lượt phân loại hôm nay. Lượt tiếp theo sẽ được cấp lại vào ngày mai.",
                        "quota": { "quota_limit": 5, "used_count": 5, "remaining": 0, "is_vip": False }
                    })
                )
            else:
                await route.continue_()

        await page.route("**/api/**", handle_rejection)
        await page.goto(predict_url, wait_until="networkidle")

        file_input = await page.query_selector("#fileInput")
        await file_input.set_input_files(str(test_img_path))
        await page.wait_for_timeout(300)

        btn = await page.query_selector("#btnPredict")
        await btn.click()
        await page.wait_for_timeout(1000)

        exh_card = await page.query_selector("#quotaExhaustedCard")
        is_exh = await exh_card.is_visible() if exh_card else False
        btn_is_dis = await btn.is_disabled()

        assert_test(is_exh is True, "Test 15.1: 429 quota exhaustion card displayed")
        assert_test(btn_is_dis is True, "Test 15.2: Button disabled after 429 quota exhaustion")
        await page.close()

        await context.close()
        await browser.close()

    server.shutdown()

    print("==================================================================")
    print(f"AUTOMATED VERIFICATION RESULTS: {passed}/{total} PASSED")
    print("==================================================================")
    if passed != total:
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(run_test_suite())
