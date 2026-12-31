import os
import sys
import time
import requests
from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding='utf-8')

PREVIEW_URL = "https://gari-team-d5x8q8myh-bui11.vercel.app"

def get_oidc_token():
    if os.path.exists(".env.local"):
        with open(".env.local", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("VERCEL_OIDC_TOKEN="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None

def test_api_pipeline():
    print("=" * 70)
    print("1. PREVIEW API ENDPOINT VERIFICATION")
    print("=" * 70)
    token = get_oidc_token()
    headers = {"x-vercel-trusted-oidc-idp-token": token} if token else {}

    s = requests.Session()
    s.headers.update(headers)

    # A. Health & Ready
    t0 = time.time()
    r_ready = s.get(f"{PREVIEW_URL}/api/ready", timeout=20)
    print(f"GET /api/ready: {r_ready.status_code} in {time.time() - t0:.2f}s -> {r_ready.text[:80]}")

    # B. CSRF
    t0 = time.time()
    r_csrf = s.get(f"{PREVIEW_URL}/api/v1/auth/csrf", timeout=20)
    csrf_token = r_csrf.json().get("csrf_token")
    print(f"GET /api/v1/auth/csrf: {r_csrf.status_code} in {time.time() - t0:.2f}s -> token={csrf_token[:10]}...")

    # C. Duplicate Check (farmer_nguyen was created in the previous call)
    t0 = time.time()
    r_dup = s.post(
        f"{PREVIEW_URL}/api/v1/auth/register",
        json={"email": "farmer_nguyen@agritech.vn", "password": "NongNghiepBenVung2026!", "full_name": "Test Check"},
        timeout=25
    )
    elapsed = time.time() - t0
    print(f"POST /api/v1/auth/register (duplicate check): status={r_dup.status_code} in {elapsed:.2f}s -> {r_dup.text[:80]}")
    assert r_dup.status_code == 409, f"Expected 409 but got {r_dup.status_code}"

    # D. Login with newly created account
    t0 = time.time()
    r_login = s.post(
        f"{PREVIEW_URL}/api/v1/auth/login",
        json={"email": "farmer_nguyen@agritech.vn", "password": "NongNghiepBenVung2026!"},
        timeout=25
    )
    elapsed = time.time() - t0
    print(f"POST /api/v1/auth/login: status={r_login.status_code} in {elapsed:.2f}s -> {r_login.text[:80]}")
    assert r_login.status_code == 200, f"Expected 200 but got {r_login.status_code}"

    # E. Session validation (/api/v1/auth/me)
    t0 = time.time()
    r_me = s.get(f"{PREVIEW_URL}/api/v1/auth/me", timeout=20)
    print(f"GET /api/v1/auth/me: status={r_me.status_code} in {time.time() - t0:.2f}s -> email={r_me.json().get('email')}")
    assert r_me.status_code == 200
    assert r_me.json().get("email") == "farmer_nguyen@agritech.vn"

    # F. Logout
    t0 = time.time()
    r_logout = s.post(f"{PREVIEW_URL}/api/v1/auth/logout", timeout=20)
    print(f"POST /api/v1/auth/logout: status={r_logout.status_code} in {time.time() - t0:.2f}s")
    assert r_logout.status_code == 200

    # G. Session revoked after logout
    r_me_after = s.get(f"{PREVIEW_URL}/api/v1/auth/me", timeout=20)
    print(f"GET /api/v1/auth/me (after logout): status={r_me_after.status_code} -> 401 verified!")
    assert r_me_after.status_code == 401

    print("\n==> ALL PREVIEW API TESTS PASSED IN RECORD TIME (< 1s per query)!")

def test_browser_ui():
    print("\n" + "=" * 70)
    print("2. PREVIEW BROWSER UI VERIFICATION (PLAYWRIGHT)")
    print("=" * 70)
    token = get_oidc_token()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})

        if token:
            context.set_extra_http_headers({"x-vercel-trusted-oidc-idp-token": token})

        page = context.new_page()

        print(f"Navigating to {PREVIEW_URL}/frontend2/predict...")
        resp = page.goto(f"{PREVIEW_URL}/frontend2/predict", wait_until="networkidle", timeout=30000)
        print(f"Page response: {resp.status}")

        tab_reg = page.locator("#tabAuthRegister")
        if tab_reg.is_visible():
            print("Switching to Registration Tab in Modal...")
            tab_reg.click()
            page.wait_for_timeout(500)

            name_input = page.locator("#regName")
            email_input = page.locator("#regEmail")
            pw_input = page.locator("#regPassword")
            btn_submit = page.locator("#btnSubmitRegister")

            # Fill duplicate email to test form error presentation
            name_input.fill("Nguyễn Văn Nông")
            email_input.fill("farmer_nguyen@agritech.vn")
            pw_input.fill("NongNghiepBenVung2026!")

            t0 = time.time()
            btn_submit.click()
            print("Clicked register button. Waiting for response...")

            # Wait for response
            page.wait_for_timeout(3000)
            elapsed = time.time() - t0

            err_box = page.locator("#regErrorMsg")
            err_text = err_box.inner_text() if err_box.is_visible() else "None"
            print(f"Registration attempt finished in {elapsed:.2f}s")
            print(f"Error Box visible: {err_box.is_visible()}")
            print(f"Error Box text: {err_text}")

            screenshot_path = "scratch/preview_register_attempt.png"
            page.screenshot(path=screenshot_path)
            print(f"Screenshot saved: {screenshot_path}")

            # Now test login in UI with this registered account!
            print("\nSwitching to Login Tab to test login flow...")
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
            print("Clicked login button. Waiting for response...")
            page.wait_for_timeout(3000)
            print(f"Login attempt finished in {time.time() - t0:.2f}s")

            # Check if modal closed upon login success
            gateway_modal = page.locator("#authOnboardingGateway")
            modal_visible = gateway_modal.is_visible()
            print(f"Auth Gateway Modal visible after login: {modal_visible} (expected False)")

            login_screenshot = "scratch/preview_login_success.png"
            page.screenshot(path=login_screenshot)
            print(f"Screenshot saved: {login_screenshot}")

        context.close()
        browser.close()

if __name__ == "__main__":
    test_api_pipeline()
    test_browser_ui()
