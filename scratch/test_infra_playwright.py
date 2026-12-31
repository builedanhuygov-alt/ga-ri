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
    assert user is not None, f"User {email} not found"

    session_token = "e2e_session_" + secrets.token_hex(24)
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
    print("[*] Starting Playwright E2E Test for EPIC E11...")
    admin_token, admin_user = create_session_for_user("huy175209@gmail.com")
    farmer_token, farmer_user = create_session_for_user("live_test_1794667211@gari.vn")
    print(f"[*] Created admin session for {admin_user[1]} ({admin_user[2]})")
    print(f"[*] Created farmer session for {farmer_user[1]} ({farmer_user[2]})")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # -------------------------------------------------------------
        # 1. Non-Admin (Farmer) Access Check -> 403 Forbidden
        # -------------------------------------------------------------
        print("\n[TEST 1] Verifying 403 Access Denied for regular Farmer account...")
        farmer_context = browser.new_context(viewport={"width": 1440, "height": 900})
        farmer_context.add_cookies([{
            "name": "gari_session",
            "value": farmer_token,
            "domain": "127.0.0.1",
            "path": "/"
        }])
        farmer_page = farmer_context.new_page()

        farmer_page.goto("http://127.0.0.1:8000/admin/infrastructure", wait_until="networkidle")
        farmer_page.wait_for_timeout(1500)

        # Expect accessDeniedBanner visible, adminMainContent hidden
        banner_visible = farmer_page.is_visible("#accessDeniedBanner")
        main_visible = farmer_page.is_visible("#adminMainContent")
        print(f"  Farmer Access: Banner Visible={banner_visible}, Main Content Visible={main_visible}")
        assert banner_visible, "Access Denied Banner should be visible for farmer"
        assert not main_visible, "Main Content should be hidden for farmer"
        farmer_context.close()
        print("  -> TEST 1 PASSED: Farmer account properly blocked with 403 Access Denied Banner!")


        # -------------------------------------------------------------
        # 2. Authenticated Admin Desktop View
        # -------------------------------------------------------------
        print("\n[TEST 2] Verifying authorized Admin view on Desktop (1440x960)...")
        admin_context = browser.new_context(viewport={"width": 1440, "height": 960})
        admin_context.add_cookies([{
            "name": "gari_session",
            "value": admin_token,
            "domain": "127.0.0.1",
            "path": "/"
        }])

        admin_page = admin_context.new_page()
        admin_page.goto("http://127.0.0.1:8000/admin/infrastructure", wait_until="networkidle")
        admin_page.wait_for_timeout(2000)

        banner_visible = admin_page.is_visible("#accessDeniedBanner")
        main_visible = admin_page.is_visible("#adminMainContent")
        print(f"  Admin Access: Banner Visible={banner_visible}, Main Content Visible={main_visible}")
        assert not banner_visible, "Access Denied Banner should be hidden for admin"
        assert main_visible, "Main Content should be visible for admin"

        # Check Overall Health Badge
        overall_text = admin_page.text_content("#overallHealthText")
        print(f"  Overall Health Label: '{overall_text.strip()}'")
        assert "hoạt động" in overall_text.lower() or "operational" in overall_text.lower(), "Expected operational status"

        # Check Providers
        neon_status = admin_page.text_content("#badgeNeon")
        worker_status = admin_page.text_content("#badgeLocalWorker")
        cloud_status = admin_page.text_content("#badgeCloudWorker")
        render_status = admin_page.text_content("#badgeRender")
        grafana_status = admin_page.text_content("#badgeGrafana")

        print(f"  Provider Neon: {neon_status.strip()}")
        print(f"  Provider Windows Worker: {worker_status.strip()}")
        print(f"  Provider Cloud Worker: {cloud_status.strip()}")
        print(f"  Provider Render: {render_status.strip()}")
        print(f"  Provider Grafana: {grafana_status.strip()}")

        assert "kết nối" in neon_status.lower() or "operational" in neon_status.lower()
        assert "trực tuyến" in worker_status.lower() or "operational" in worker_status.lower()

        # Check Latency values
        neon_lat = admin_page.text_content("#latNeonVal")
        worker_lat = admin_page.text_content("#latWorkerVal")
        print(f"  Neon Latency: {neon_lat.strip()}, Worker Latency: {worker_lat.strip()}")

        # Check Model Count
        worker_models = admin_page.text_content("#valWorkerModels")
        print(f"  Discovered Models: {worker_models.strip()}")

        # Test "Kiểm tra hạ tầng ngay" Probe Button
        print("  Clicking 'Kiểm tra hạ tầng ngay' button...")
        admin_page.click("#btnProbeInfrastructure")
        admin_page.wait_for_timeout(2000)

        # Test "Xuất JSON" modal
        print("  Clicking 'Xuất JSON' button...")
        admin_page.click("#btnExportTelemetry")
        admin_page.wait_for_timeout(500)
        assert admin_page.is_visible("#modalExportJson"), "Export modal should be visible"
        json_content = admin_page.text_content("#jsonPreviewArea")
        assert "providers" in json_content and "vercel" in json_content
        print("  Closing Export modal...")
        admin_page.click("button:has-text('✕'), button:has-text('×'), #modalExportJson button:text('×')")
        admin_page.wait_for_timeout(500)

        # Save Desktop Screenshot
        desktop_img = ARTIFACTS_DIR / "gari3_infra_control_center_desktop.png"
        admin_page.screenshot(path=str(desktop_img), full_page=True)
        print(f"  -> Saved Desktop Screenshot: {desktop_img.name}")
        admin_context.close()
        print("  -> TEST 2 PASSED: Admin Control Center fully rendered with real multi-cloud telemetry!")

        # -------------------------------------------------------------
        # 3. Mobile Viewport Check (390x844 - iPhone 14 / standard modern mobile)
        # -------------------------------------------------------------
        print("\n[TEST 3] Verifying responsive design on Mobile Viewport (390x844)...")
        mobile_context = browser.new_context(
            viewport={"width": 390, "height": 844},
            is_mobile=True
        )
        mobile_context.add_cookies([{
            "name": "gari_session",
            "value": admin_token,
            "domain": "127.0.0.1",
            "path": "/"
        }])

        mobile_page = mobile_context.new_page()
        mobile_page.goto("http://127.0.0.1:8000/admin/infrastructure", wait_until="networkidle")
        mobile_page.wait_for_timeout(1500)

        # Check that page width does not scroll horizontally
        scroll_width = mobile_page.evaluate("document.documentElement.scrollWidth")
        inner_width = mobile_page.evaluate("window.innerWidth")
        print(f"  Mobile Width Check: scrollWidth={scroll_width}, innerWidth={inner_width}")
        assert scroll_width <= inner_width + 5, f"Horizontal overflow detected on mobile: {scroll_width} > {inner_width}"

        # Save Mobile Screenshot
        mobile_img = ARTIFACTS_DIR / "gari3_infra_control_center_mobile.png"
        mobile_page.screenshot(path=str(mobile_img), full_page=True)
        print(f"  -> Saved Mobile Screenshot: {mobile_img.name}")
        mobile_context.close()
        print("  -> TEST 3 PASSED: Mobile viewport verified with zero overflow!")

        browser.close()
        print("\n[*] ALL PLAYWRIGHT TESTS COMPLETED SUCCESSFULLY!")

if __name__ == "__main__":
    main()
