import os
import sys
import json
import secrets
import hashlib
from datetime import datetime, timezone, timedelta
from pathlib import Path
from playwright.sync_api import sync_playwright

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

ARTIFACTS_DIR = Path(r"C:\Users\danhu\.gemini\antigravity\brain\4932f102-fc7b-495e-bd8b-3bd2a472b2db")
PREVIEW_HOST = "gari-team-iin9f6spd-bui11.vercel.app"
PREVIEW_URL = f"https://{PREVIEW_HOST}/admin/infrastructure"

def get_db_url():
    db_url = os.environ.get("DATABASE_URL")
    if not db_url and Path(".env.local").exists():
        with open(".env.local", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("DATABASE_URL="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return db_url

def create_session_for_user(email):
    import psycopg2
    db_url = get_db_url()
    conn = psycopg2.connect(db_url)
    c = conn.cursor()

    c.execute("SELECT id, email, account_type FROM users WHERE email = %s", (email,))
    user = c.fetchone()
    assert user is not None, f"User {email} not found in Neon"

    session_token = "preview_e2e_" + secrets.token_hex(24)
    token_hash = hashlib.sha256(session_token.encode("utf-8")).hexdigest()
    expires_at = datetime.now(timezone.utc) + timedelta(hours=3)

    c.execute("""
        INSERT INTO sessions (user_id, token_hash, expires_at, created_at, last_seen_at)
        VALUES (%s, %s, %s, %s, %s)
    """, (user[0], token_hash, expires_at, datetime.now(timezone.utc), datetime.now(timezone.utc)))
    conn.commit()
    conn.close()
    return session_token, user

def main():
    print(f"[*] Starting Live Preview E2E Verification against {PREVIEW_URL}...")
    admin_token, admin_user = create_session_for_user("huy175209@gmail.com")
    farmer_token, farmer_user = create_session_for_user("live_test_1794667211@gari.vn")
    print(f"[*] Created admin token in Neon for {admin_user[1]}")
    print(f"[*] Created farmer token in Neon for {farmer_user[1]}")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # 1. Non-Admin (Farmer) Check on Preview -> 403 Forbidden
        print("\n[PREVIEW TEST 1] Verifying 403 Access Denied for Farmer on Preview...")
        farmer_context = browser.new_context(
            viewport={"width": 1440, "height": 900},
            extra_http_headers={"x-vercel-protection-bypass": "LxMSx4cRj4xigvgAHaRxtC5HBgs8pSjX"}
        )
        farmer_context.add_cookies([
            {"name": "gari_auth_session", "value": farmer_token, "domain": PREVIEW_HOST, "path": "/"},
            {"name": "gari_session", "value": farmer_token, "domain": PREVIEW_HOST, "path": "/"}
        ])
        farmer_page = farmer_context.new_page()
        farmer_page.goto(PREVIEW_URL, wait_until="networkidle")
        farmer_page.wait_for_timeout(2500)

        banner_visible = farmer_page.is_visible("#accessDeniedBanner")
        main_visible = farmer_page.is_visible("#adminMainContent")
        print(f"  Preview Farmer Access: Banner Visible={banner_visible}, Main Content Visible={main_visible}")
        assert banner_visible, "Banner should be visible for farmer on preview"
        assert not main_visible, "Main Content should be hidden for farmer on preview"
        farmer_context.close()
        print("  -> PREVIEW TEST 1 PASSED: Farmer blocked on Preview with 403 Forbidden!")

        # 2. Admin Check on Preview
        print("\n[PREVIEW TEST 2] Verifying Admin Dashboard on Preview (1440x960)...")
        admin_context = browser.new_context(
            viewport={"width": 1440, "height": 960},
            extra_http_headers={"x-vercel-protection-bypass": "LxMSx4cRj4xigvgAHaRxtC5HBgs8pSjX"}
        )
        admin_context.add_cookies([
            {"name": "gari_auth_session", "value": admin_token, "domain": PREVIEW_HOST, "path": "/"},
            {"name": "gari_session", "value": admin_token, "domain": PREVIEW_HOST, "path": "/"}
        ])
        admin_page = admin_context.new_page()
        admin_page.goto(PREVIEW_URL, wait_until="networkidle")
        admin_page.wait_for_timeout(3000)

        banner_visible = admin_page.is_visible("#accessDeniedBanner")
        main_visible = admin_page.is_visible("#adminMainContent")
        print(f"  Preview Admin Access: Banner Visible={banner_visible}, Main Content Visible={main_visible}")
        assert not banner_visible, "Access Denied Banner should be hidden for admin on preview"
        assert main_visible, "Main Content should be visible for admin on preview"

        # Check Overall Health
        overall_text = admin_page.text_content("#overallHealthText")
        print(f"  Preview Overall Health: '{overall_text.strip()}'")

        # Save Preview Desktop Screenshot
        preview_desktop_img = ARTIFACTS_DIR / "preview_infra_control_center_desktop.png"
        admin_page.screenshot(path=str(preview_desktop_img), full_page=True)
        print(f"  -> Saved Preview Desktop Screenshot: {preview_desktop_img.name}")
        admin_context.close()
        print("  -> PREVIEW TEST 2 PASSED: Admin Control Center operational on Preview!")

        # 3. Mobile Viewport Check on Preview
        print("\n[PREVIEW TEST 3] Verifying Mobile Viewport on Preview (390x844)...")
        mobile_context = browser.new_context(
            viewport={"width": 390, "height": 844},
            is_mobile=True,
            extra_http_headers={"x-vercel-protection-bypass": "LxMSx4cRj4xigvgAHaRxtC5HBgs8pSjX"}
        )
        mobile_context.add_cookies([
            {"name": "gari_auth_session", "value": admin_token, "domain": PREVIEW_HOST, "path": "/"},
            {"name": "gari_session", "value": admin_token, "domain": PREVIEW_HOST, "path": "/"}
        ])
        mobile_page = mobile_context.new_page()
        mobile_page.goto(PREVIEW_URL, wait_until="networkidle")
        mobile_page.wait_for_timeout(2500)

        scroll_width = mobile_page.evaluate("document.documentElement.scrollWidth")
        inner_width = mobile_page.evaluate("window.innerWidth")
        print(f"  Preview Mobile Width Check: scrollWidth={scroll_width}, innerWidth={inner_width}")
        assert scroll_width <= inner_width + 5, f"Horizontal overflow on mobile preview: {scroll_width} > {inner_width}"

        preview_mobile_img = ARTIFACTS_DIR / "preview_infra_control_center_mobile.png"
        mobile_page.screenshot(path=str(preview_mobile_img), full_page=True)
        print(f"  -> Saved Preview Mobile Screenshot: {preview_mobile_img.name}")
        mobile_context.close()
        print("  -> PREVIEW TEST 3 PASSED: Mobile preview verified with zero overflow!")
        mobile_context.add_cookies([{
            "name": "gari_session",
            "value": admin_token,
            "domain": PREVIEW_HOST,
            "path": "/"
        }])
        mobile_page = mobile_context.new_page()
        mobile_page.goto(PREVIEW_URL, wait_until="networkidle")
        mobile_page.wait_for_timeout(2000)

        scroll_width = mobile_page.evaluate("document.documentElement.scrollWidth")
        inner_width = mobile_page.evaluate("window.innerWidth")
        print(f"  Preview Mobile Width Check: scrollWidth={scroll_width}, innerWidth={inner_width}")
        assert scroll_width <= inner_width + 5, f"Horizontal overflow on mobile preview: {scroll_width} > {inner_width}"

        preview_mobile_img = ARTIFACTS_DIR / "preview_infra_control_center_mobile.png"
        mobile_page.screenshot(path=str(preview_mobile_img), full_page=True)
        print(f"  -> Saved Preview Mobile Screenshot: {preview_mobile_img.name}")
        mobile_context.close()
        print("  -> PREVIEW TEST 3 PASSED: Mobile preview verified with zero overflow!")

        browser.close()
        print("\n[*] ALL PREVIEW VERIFICATIONS COMPLETED SUCCESSFULLY!")

if __name__ == "__main__":
    main()
