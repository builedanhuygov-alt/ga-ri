import os
import sys
import time
import requests
from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding='utf-8')

PROD_URL = "https://gari-team.vercel.app"

def test_prod_api():
    print("=" * 70)
    print("GARI PRODUCTION AUTH SMOKE TEST (API PIPELINE)")
    print(f"Target: {PROD_URL}")
    print("=" * 70)

    s = requests.Session()

    # 1. Ready probe
    t0 = time.time()
    r_ready = s.get(f"{PROD_URL}/api/ready", timeout=20)
    latency_ready = time.time() - t0
    print(f"GET /api/ready: {r_ready.status_code} in {latency_ready:.2f}s -> {r_ready.text[:80]}")
    assert r_ready.status_code == 200

    # 2. CSRF
    t0 = time.time()
    r_csrf = s.get(f"{PROD_URL}/api/v1/auth/csrf", timeout=20)
    latency_csrf = time.time() - t0
    csrf_token = r_csrf.json().get("csrf_token")
    print(f"GET /api/v1/auth/csrf: {r_csrf.status_code} in {latency_csrf:.2f}s -> csrf_token={csrf_token[:10]}...")
    assert r_csrf.status_code == 200

    # 3. Duplicate Registration Check
    t0 = time.time()
    r_dup = s.post(
        f"{PROD_URL}/api/v1/auth/register",
        json={"email": "farmer_nguyen@agritech.vn", "password": "NongNghiepBenVung2026!", "full_name": "Test Check"},
        timeout=25
    )
    latency_dup = time.time() - t0
    print(f"POST /api/v1/auth/register (duplicate): status={r_dup.status_code} in {latency_dup:.2f}s -> {r_dup.text[:80]}")
    assert r_dup.status_code == 409

    # 4. Login with newly verified account
    t0 = time.time()
    r_login = s.post(
        f"{PROD_URL}/api/v1/auth/login",
        json={"email": "farmer_nguyen@agritech.vn", "password": "NongNghiepBenVung2026!"},
        timeout=25
    )
    latency_login = time.time() - t0
    print(f"POST /api/v1/auth/login: status={r_login.status_code} in {latency_login:.2f}s -> {r_login.text[:80]}")
    assert r_login.status_code == 200
    assert r_login.json().get("success") is True

    # 5. Session probe (/api/v1/auth/me)
    t0 = time.time()
    r_me = s.get(f"{PROD_URL}/api/v1/auth/me", timeout=20)
    latency_me = time.time() - t0
    print(f"GET /api/v1/auth/me: status={r_me.status_code} in {latency_me:.2f}s -> email={r_me.json().get('email')}")
    assert r_me.status_code == 200
    assert r_me.json().get("email") == "farmer_nguyen@agritech.vn"

    # 6. Logout
    t0 = time.time()
    r_logout = s.post(f"{PROD_URL}/api/v1/auth/logout", timeout=20)
    latency_logout = time.time() - t0
    print(f"POST /api/v1/auth/logout: status={r_logout.status_code} in {latency_logout:.2f}s")
    assert r_logout.status_code == 200

    # 7. Post-logout session revocation check
    r_me_after = s.get(f"{PROD_URL}/api/v1/auth/me", timeout=20)
    print(f"GET /api/v1/auth/me (post-logout): status={r_me_after.status_code} -> 401 verified!")
    assert r_me_after.status_code == 401

    print("\n==> PRODUCTION API PIPELINE VERIFIED SUCCESSFULLY!")

def test_prod_browser_ui():
    print("\n" + "=" * 70)
    print("GARI PRODUCTION AUTH SMOKE TEST (PLAYWRIGHT BROWSER UI)")
    print(f"Target: {PROD_URL}/frontend2/predict")
    print("=" * 70)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        # Completely unauthenticated context
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        print(f"Navigating to {PROD_URL}/frontend2/predict...")
        resp = page.goto(f"{PROD_URL}/frontend2/predict", wait_until="networkidle", timeout=30000)
        print(f"Page response: {resp.status}")

        # Check Registration error presentation in Modal
        tab_reg = page.locator("#tabAuthRegister")
        if tab_reg.is_visible():
            print("Testing Registration UI form...")
            tab_reg.click()
            page.wait_for_timeout(500)

            name_input = page.locator("#regName")
            email_input = page.locator("#regEmail")
            pw_input = page.locator("#regPassword")
            btn_submit = page.locator("#btnSubmitRegister")

            name_input.fill("Nguyễn Văn Nông")
            email_input.fill("farmer_nguyen@agritech.vn")
            pw_input.fill("NongNghiepBenVung2026!")

            t0 = time.time()
            btn_submit.click()
            print("Clicked register button. Waiting for response...")
            page.wait_for_timeout(3500)
            elapsed = time.time() - t0

            err_box = page.locator("#regErrorMsg")
            err_text = err_box.inner_text() if err_box.is_visible() else "None"
            print(f"Registration response in {elapsed:.2f}s: Error text = '{err_text}'")

            # Test Login in UI
            print("\nTesting Login UI form...")
            tab_login = page.locator("#tabAuthLogin")
            tab_login.click()
            page.wait_for_timeout(500)

            login_email = page.locator("#loginEmail")
            login_pw = page.locator("#loginPassword")
            btn_login = page.locator("#btnSubmitLogin")

            login_email.fill("farmer_nguyen@agritech.vn")
            login_pw.fill("NongNghiepBenVung2026!")

            t0 = time.time()
            btn_login.click()
            print("Clicked login button. Waiting for modal closure...")
            page.wait_for_timeout(3500)
            print(f"Login completed in {time.time() - t0:.2f}s")

            gateway_modal = page.locator("#authOnboardingGateway")
            modal_visible = gateway_modal.is_visible()
            print(f"Auth Gateway Modal visible after login: {modal_visible} (expected False)")

            screenshot_path = r"C:\Users\danhu\.gemini\antigravity\brain\4932f102-fc7b-495e-bd8b-3bd2a472b2db\prod_auth_login_success.png"
            page.screenshot(path=screenshot_path)
            print(f"Screenshot saved to: {screenshot_path}")

        context.close()
        browser.close()

if __name__ == "__main__":
    test_prod_api()
    test_prod_browser_ui()
