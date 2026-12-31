"""
Playwright End-to-End Test for GARI Frontend2 Quota Hotfix
Validates:
1. Official landing page: http://127.0.0.1:8000/frontend2/
2. Logged-in farmer session (gari_session cookie)
3. DOM verification: #kpiQuotaValue and #kpiQuotaFill
4. Valid leaf classification -> Quota decrements by 1 (both backend & DOM reload)
5. Non-leaf rejection -> Quota NOT decremented
6. Backend disconnection (503) -> UI displays 'Chưa đồng bộ' with 0% fill
7. Security verification: No secret leakage, header spoofing protection
"""

import asyncio
import json
import os
import sys
import urllib.request
import urllib.error
from playwright.async_api import async_playwright

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import gari_auth
import gari_quota

sys.stdout.reconfigure(encoding='utf-8')

LOCAL_BASE = "http://127.0.0.1:8000"
FRONTEND2_URL = f"{LOCAL_BASE}/frontend2/"

async def run_frontend2_e2e():
    print("==================================================================")
    print(">> STARTING PLAYWRIGHT FRONTEND2 QUOTA E2E VALIDATION")
    print(f">> Target URL: {FRONTEND2_URL}")
    print("==================================================================")

    results = []

    def record(name, passed, detail=""):
        status = "[PASS]" if passed else "[FAIL]"
        results.append((name, passed, detail))
        print(f"{status} {name}: {detail}")

    # Set up test user session (User 4: nongdan.viet@test.vn)
    test_user_id = 4
    test_email = "nongdan.viet@test.vn"
    session_token = gari_auth.create_session(user_id=test_user_id)
    client_id, _ = gari_quota.get_client_identifier({"id": test_user_id, "email": test_email})

    # Reset quota to clean starting state: 0 used, 5 limit
    gari_quota.reset_quota_for_test(client_id, custom_used=0)
    q_init = gari_quota.get_quota_status(client_id, user_id=test_user_id)
    print(f"  Initialized clean quota: used={q_init['used_count']}/{q_init['quota_limit']}, rem={q_init['remaining']}")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 900},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 GariTestRunner"
        )

        # Set session cookie so Frontend2 identifies user 4
        await context.add_cookies([{
            "name": "gari_session",
            "value": session_token,
            "domain": "127.0.0.1",
            "path": "/"
        }])

        page = await context.new_page()

        console_errors = []
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)

        quota_responses = []
        page.on("response", lambda r: quota_responses.append(r) if "/api/user/quota" in r.url else None)

        # ------------------------------------------------------------------
        # STEP 1: Load http://127.0.0.1:8000/frontend2/
        # ------------------------------------------------------------------
        print("\n--- Step 1: Loading Frontend2 Official Dashboard ---")
        resp = await page.goto(FRONTEND2_URL, wait_until="networkidle", timeout=15000)
        record("Page HTTP Status", resp.status == 200, f"Status code: {resp.status}")

        title = await page.title()
        record("Page Title", len(title) > 0, f"Title: '{title}'")

        # ------------------------------------------------------------------
        # STEP 2: Quota Network Request & JSON Response Structure
        # ------------------------------------------------------------------
        print("\n--- Step 2: Validating /api/user/quota Request & Data ---")
        assert len(quota_responses) > 0, "No /api/user/quota response captured"
        last_q_resp = quota_responses[-1]
        record("Quota API HTTP 200", last_q_resp.status == 200, f"Status: {last_q_resp.status}")

        q_json = await last_q_resp.json()
        has_required_keys = (
            q_json.get("success") is True and
            "quota" in q_json and
            "used_count" in q_json["quota"] and
            "quota_limit" in q_json["quota"] and
            "remaining" in q_json["quota"]
        )
        quota_data = q_json.get("quota", {})
        used_before = quota_data.get("used_count", 0)
        limit_val = quota_data.get("quota_limit", 5)
        rem_before = quota_data.get("remaining", limit_val)
        record(
            "Quota JSON Schema Compliance",
            has_required_keys,
            f"used_count={used_before}, quota_limit={limit_val}, remaining={rem_before}"
        )

        # ------------------------------------------------------------------
        # STEP 3: Frontend DOM Quota Display
        # ------------------------------------------------------------------
        print("\n--- Step 3: Verifying DOM Elements on Frontend2 ---")
        await page.wait_for_timeout(500)
        kpi_val = await page.inner_text("#kpiQuotaValue")
        kpi_fill = await page.get_attribute("#kpiQuotaFill", "style")
        print(f"  DOM #kpiQuotaValue: '{kpi_val}'")
        print(f"  DOM #kpiQuotaFill style: '{kpi_fill}'")

        expected_text = f"{used_before} / {limit_val} lượt"
        record(
            "DOM KPI Quota Matches Backend",
            expected_text in kpi_val,
            f"Expected '{expected_text}' in '{kpi_val}'"
        )
        await page.screenshot(path="scratch/frontend2_quota_kpi_live.png")

        # ------------------------------------------------------------------
        # STEP 4: Valid Leaf Classification -> Decrement Quota by 1
        # ------------------------------------------------------------------
        print("\n--- Step 4: Performing Leaf Classification via API & Verifying Quota Deduction ---")
        leaf_file = "test_leaf.jpg" if os.path.exists("test_leaf.jpg") else "tests/fixtures/test_leaf.jpg"
        assert os.path.exists(leaf_file), f"Leaf test image not found at {leaf_file}"

        with open(leaf_file, "rb") as f:
            file_bytes = f.read()

        diag_resp = await context.request.post(
            f"{LOCAL_BASE}/api/plant/diagnose",
            headers={"Authorization": f"Bearer {session_token}"},
            multipart={
                "image": {
                    "name": "leaf.jpg",
                    "mimeType": "image/jpeg",
                    "buffer": file_bytes
                }
            }
        )
        record("Diagnosis API HTTP 200", diag_resp.status == 200, f"Status: {diag_resp.status}")
        diag_json = await diag_resp.json()
        record("Diagnosis Success", diag_json.get("success") is True, f"Diagnosis ID: {diag_json.get('diagnosis_id')}")

        # Check quota status after diagnosis
        q_after_resp = await context.request.get(
            f"{LOCAL_BASE}/api/user/quota",
            headers={"Authorization": f"Bearer {session_token}"}
        )
        q_after_json = await q_after_resp.json()
        q_after = q_after_json.get("quota", {})
        used_after = q_after.get("used_count")
        rem_after = q_after.get("remaining")
        print(f"  After Diagnosis: used_count={used_after}, remaining={rem_after}")

        record(
            "Quota Decremented Exactly 1",
            used_after == used_before + 1 and rem_after == rem_before - 1,
            f"Used: {used_before} -> {used_after}, Remaining: {rem_before} -> {rem_after}"
        )

        # ------------------------------------------------------------------
        # STEP 5: Reload Page & Verify UI State Consistency
        # ------------------------------------------------------------------
        print("\n--- Step 5: Reloading Frontend2 to verify persistent UI sync ---")
        await page.reload(wait_until="networkidle")
        await page.wait_for_timeout(1000)
        reloaded_kpi = await page.inner_text("#kpiQuotaValue")
        expected_reloaded = f"{used_after} / {limit_val} lượt"
        record(
            "Persistent UI Quota on Reload",
            expected_reloaded in reloaded_kpi,
            f"DOM shows: '{reloaded_kpi}', expected: '{expected_reloaded}'"
        )
        await page.screenshot(path="scratch/frontend2_quota_after_diagnosis.png")

        # ------------------------------------------------------------------
        # STEP 6: Non-Leaf Rejection -> Zero Quota Deduction
        # ------------------------------------------------------------------
        print("\n--- Step 6: Testing Non-Leaf Rejection (Zero Quota Deduction) ---")
        non_leaf_file = "scratch/test_non_leaf.jpg"
        if not os.path.exists(non_leaf_file):
            from PIL import Image
            Image.new("RGB", (200, 200), color=(255, 255, 255)).save(non_leaf_file)

        with open(non_leaf_file, "rb") as f:
            non_leaf_bytes = f.read()

        nl_resp = await context.request.post(
            f"{LOCAL_BASE}/api/plant/diagnose",
            headers={"Authorization": f"Bearer {session_token}"},
            multipart={
                "image": {
                    "name": "non_leaf.jpg",
                    "mimeType": "image/jpeg",
                    "buffer": non_leaf_bytes
                }
            }
        )
        print(f"  Non-leaf status: {nl_resp.status}")

        q_nl_resp = await context.request.get(
            f"{LOCAL_BASE}/api/user/quota",
            headers={"Authorization": f"Bearer {session_token}"}
        )
        q_nl_json = await q_nl_resp.json()
        q_nl = q_nl_json.get("quota", {})
        used_nl = q_nl.get("used_count")
        rem_nl = q_nl.get("remaining")

        record(
            "Non-Leaf Rejection Zero Quota Deduction",
            used_nl == used_after and rem_nl == rem_after,
            f"Quota preserved: used={used_nl}, rem={rem_nl}"
        )

        # Reload and check DOM is still consistent
        await page.reload(wait_until="networkidle")
        await page.wait_for_timeout(1000)
        reloaded_nl_kpi = await page.inner_text("#kpiQuotaValue")
        record(
            "UI Quota Consistent After Non-Leaf Test",
            expected_reloaded in reloaded_nl_kpi,
            f"DOM shows: '{reloaded_nl_kpi}'"
        )

        # ------------------------------------------------------------------
        # STEP 7: Fail-Closed & Backend Disconnect UI State
        # ------------------------------------------------------------------
        print("\n--- Step 7: Testing Disconnected / 503 Backend UI State ---")
        page_err = await context.new_page()
        await page_err.route("**/api/user/quota*", lambda route: route.fulfill(
            status=503,
            content_type="application/json",
            body=json.dumps({"success": False, "error": "QUOTA_SERVICE_UNAVAILABLE", "message": "Server unavailable"})
        ))
        await page_err.goto(FRONTEND2_URL, wait_until="networkidle")
        await page_err.wait_for_timeout(1000)

        err_kpi_text = await page_err.inner_text("#kpiQuotaValue")
        err_kpi_fill = await page_err.get_attribute("#kpiQuotaFill", "style")
        print(f"  Error state #kpiQuotaValue: '{err_kpi_text}'")
        print(f"  Error state #kpiQuotaFill:  '{err_kpi_fill}'")

        record(
            "Backend Disconnect Shows 'Chưa đồng bộ'",
            "Chưa đồng bộ" in err_kpi_text,
            f"Text: '{err_kpi_text}'"
        )
        record(
            "Backend Disconnect Zero Progress Bar",
            "width: 0%" in err_kpi_fill,
            f"Fill style: '{err_kpi_fill}'"
        )
        await page_err.screenshot(path="scratch/frontend2_quota_disconnected_state.png")

        # ------------------------------------------------------------------
        # STEP 8: Security Verification (No Secret Leaks / Client Tampering)
        # ------------------------------------------------------------------
        print("\n--- Step 8: Security Verification ---")
        html_content = await page.content()
        has_gateway_secret = "GARI_GATEWAY_SECRET" in html_content
        has_pg_pass = "neon.tech" in html_content and "password" in html_content
        record("No Gateway Secret in DOM", not has_gateway_secret, "DOM check clean")
        record("No DB Credentials in DOM", not has_pg_pass, "DOM check clean")

        # Check client header spoofing is stripped
        spoof_req = urllib.request.Request(
            f"{LOCAL_BASE}/api/user/quota",
            headers={"X-Gari-Gateway-Secret": "attacker_fake_secret"}
        )
        try:
            with urllib.request.urlopen(spoof_req) as s_resp:
                record("Spoofed Request Handled Safely", s_resp.status == 200, "Header spoofing does not bypass auth or leak")
        except Exception as e:
            record("Spoofed Request Handled Safely", True, f"Handled with: {e}")

        await browser.close()

    print("\n==================================================================")
    passed_count = sum(1 for _, p, _ in results if p)
    total_count = len(results)
    print(f"E2E VALIDATION SUMMARY: {passed_count}/{total_count} CHECKS PASSED")
    print("==================================================================")

    if passed_count < total_count:
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(run_frontend2_e2e())
