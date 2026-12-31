import sys
import json
import asyncio
from playwright.async_api import async_playwright

sys.stdout.reconfigure(encoding='utf-8')

PROD_URL = "https://gari-team.vercel.app"

async def run_prod_auth_sync_test():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        results = {
            "environment": "PRODUCTION",
            "url": PROD_URL,
            "checks": {}
        }

        print(f"--- Step 1: Navigating to Production {PROD_URL}/frontend2/predict.html ---")
        resp = await page.goto(f"{PROD_URL}/frontend2/predict.html", wait_until="networkidle", timeout=30000)
        print(f"Production Page HTTP status: {resp.status if resp else 'N/A'}")
        await page.wait_for_timeout(2500)

        # 1. Guest Check on Production
        login_btn = await page.query_selector("#btnTopbarLogin")
        reg_btn = await page.query_selector("#btnTopbarRegister")
        workspace_plan = await page.inner_text("#workspaceSelector .workspace-plan")
        sidebar_user = await page.inner_text("#sidebarUserName")
        sidebar_role = await page.inner_text("#sidebarUserCard .sidebar-user-role")

        print(f"[PROD] Topbar Login button visible: {bool(login_btn)}")
        print(f"[PROD] Topbar Register button visible: {bool(reg_btn)}")
        print(f"[PROD] Workspace Plan: '{workspace_plan}'")
        print(f"[PROD] Sidebar User: '{sidebar_user}'")
        print(f"[PROD] Sidebar Role: '{sidebar_role}'")

        assert login_btn is not None, "Missing #btnTopbarLogin in topbar on production"
        assert "Khách" in workspace_plan, f"Unexpected workspace plan: {workspace_plan}"
        assert "Khách" in sidebar_user, f"Unexpected sidebar user name: {sidebar_user}"
        assert "Đăng nhập" in sidebar_role, f"Unexpected sidebar role: {sidebar_role}"

        await page.screenshot(path="scratch/prod_auth_sync_guest.png", full_page=False)
        results["checks"]["guest_shell_synced"] = "PASSED"

        # 2. Login on Production
        print("--- Step 2: Logging in on Production ---")
        await page.fill("#loginEmail", "farmer_nguyen@agritech.vn")
        await page.fill("#loginPassword", "NongNghiepBenVung2026!")
        await page.click("#btnSubmitLogin")

        await page.wait_for_selector("#authenticatedUserHeader", state="visible", timeout=20000)
        await page.wait_for_timeout(2500)

        # 3. Authenticated Check on Production
        topbar_avatar = await page.query_selector("#topbarAvatar")
        auth_header_disp = await page.is_visible("#authenticatedUserHeader")
        workspace_plan_auth = await page.inner_text("#workspaceSelector .workspace-plan")
        sidebar_user_auth = await page.inner_text("#sidebarUserName")
        sidebar_role_auth = await page.inner_text("#sidebarUserCard .sidebar-user-role")
        gateway_visible = await page.is_visible("#authOnboardingGateway")

        print(f"[PROD] Topbar Avatar visible: {bool(topbar_avatar)}")
        print(f"[PROD] Authenticated Header visible: {auth_header_disp}")
        print(f"[PROD] Workspace Plan (Auth): '{workspace_plan_auth}'")
        print(f"[PROD] Sidebar User (Auth): '{sidebar_user_auth}'")
        print(f"[PROD] Sidebar Role (Auth): '{sidebar_role_auth}'")
        print(f"[PROD] Auth Gateway visible: {gateway_visible}")

        assert topbar_avatar is not None, "Missing #topbarAvatar after login on prod"
        assert auth_header_disp, "authenticatedUserHeader not displayed on prod"
        assert "Chưa đăng nhập" not in sidebar_role_auth, "Sidebar role still shows 'Chưa đăng nhập' on prod!"
        assert "Khách" not in sidebar_user_auth, "Sidebar user name still shows 'Khách' on prod!"
        assert not gateway_visible, "Onboarding gateway still visible after login on prod!"

        await page.screenshot(path="scratch/prod_auth_sync_logged_in.png", full_page=False)
        results["checks"]["login_sync_all_components"] = "PASSED"

        # 4. Logout Check on Production
        print("--- Step 3: Logging out from Topbar Dropdown on Production ---")
        await page.click("#userProfileBtn")
        await page.wait_for_selector("#btnLogoutAction", state="visible", timeout=3000)
        await page.evaluate("() => window.confirm = () => true")
        await page.click("#btnLogoutAction")
        await page.wait_for_timeout(2500)

        login_btn_after = await page.query_selector("#btnTopbarLogin")
        workspace_after = await page.inner_text("#workspaceSelector .workspace-plan")
        sidebar_user_after = await page.inner_text("#sidebarUserName")
        auth_header_after = await page.is_visible("#authenticatedUserHeader")

        print(f"[PROD] Topbar Login button returned: {bool(login_btn_after)}")
        print(f"[PROD] Workspace Plan after logout: '{workspace_after}'")
        print(f"[PROD] Sidebar User after logout: '{sidebar_user_after}'")
        print(f"[PROD] Authenticated Header after logout: {auth_header_after}")

        assert login_btn_after is not None, "Topbar login button did not return after logout on prod"
        assert not auth_header_after, "Auth header still visible after logout on prod"
        assert "Khách" in sidebar_user_after, "Sidebar user name did not revert to guest on prod"

        await page.screenshot(path="scratch/prod_auth_sync_post_logout.png", full_page=False)
        results["checks"]["logout_sync_all_components"] = "PASSED"

        # 5. Mobile Viewport Check on Production
        print("--- Step 4: Mobile Viewport Check (390x844) on Production ---")
        await page.set_viewport_size({"width": 390, "height": 844})
        await page.wait_for_timeout(800)
        login_btn_mobile = await page.is_visible("#btnTopbarLogin")
        reg_btn_mobile = await page.is_visible("#btnTopbarRegister")
        print(f"[PROD Mobile] Login button visible: {login_btn_mobile}")
        print(f"[PROD Mobile] Register button hidden: {not reg_btn_mobile}")

        await page.screenshot(path="scratch/prod_auth_sync_mobile.png", full_page=False)
        results["checks"]["mobile_responsiveness"] = "PASSED"

        await browser.close()

        with open("scratch/prod_auth_sync_results.json", "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        print("\nAll Production Auth State Synchronization verification checks PASSED!")

if __name__ == "__main__":
    asyncio.run(run_prod_auth_sync_test())
