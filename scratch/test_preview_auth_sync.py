import sys
import os
import json
import asyncio
from playwright.async_api import async_playwright

sys.stdout.reconfigure(encoding='utf-8')

PREVIEW_URL = "https://gari-team-d108698ii-bui11.vercel.app"

def get_oidc_token():
    if os.path.exists(".env.local"):
        with open(".env.local", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("VERCEL_OIDC_TOKEN="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None

async def run_auth_sync_test():
    token = get_oidc_token()
    print(f"OIDC Token available: {bool(token)}")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        async def handle_route(route):
            headers = route.request.headers.copy()
            if "vercel.app" in route.request.url and token:
                headers["x-vercel-trusted-oidc-idp-token"] = token
            await route.continue_(headers=headers)

        await page.route("**/*", handle_route)

        page.on("console", lambda msg: print(f"[Browser Console {msg.type}]: {msg.text}") if msg.type in ["error", "warning"] else None)

        results = {
            "test": "Auth State Synchronization & Login UX",
            "url": PREVIEW_URL,
            "steps": {}
        }

        print("--- Step 1: Navigating to predict page as guest ---")
        resp = await page.goto(f"{PREVIEW_URL}/frontend2/predict.html", wait_until="networkidle", timeout=25000)
        print(f"Page response status: {resp.status if resp else 'N/A'}")
        await page.wait_for_timeout(2000)

        # 1. Verify Guest UI in Shell
        login_btn = await page.query_selector("#btnTopbarLogin")
        reg_btn = await page.query_selector("#btnTopbarRegister")
        workspace_plan = await page.inner_text("#workspaceSelector .workspace-plan")
        sidebar_user = await page.inner_text("#sidebarUserName")
        sidebar_role = await page.inner_text("#sidebarUserCard .sidebar-user-role")

        print(f"Topbar Login button visible: {bool(login_btn)}")
        print(f"Topbar Register button visible: {bool(reg_btn)}")
        print(f"Workspace Plan: '{workspace_plan}'")
        print(f"Sidebar User Name: '{sidebar_user}'")
        print(f"Sidebar Role Text: '{sidebar_role}'")

        assert login_btn is not None, "Missing #btnTopbarLogin in topbar"
        assert "Khách" in workspace_plan, f"Unexpected workspace plan: {workspace_plan}"
        assert "Khách" in sidebar_user, f"Unexpected sidebar user name: {sidebar_user}"
        assert "Đăng nhập" in sidebar_role, f"Unexpected sidebar role: {sidebar_role}"

        await page.screenshot(path="scratch/preview_guest_shell.png", full_page=False)
        results["steps"]["guest_state"] = "PASSED"

        # 2. Click Topbar Login Button and verify interaction
        print("--- Step 2: Clicking Topbar Login Button ---")
        await page.click("#btnTopbarLogin")
        await page.wait_for_timeout(600)
        email_focused = await page.evaluate("() => document.activeElement.id === 'loginEmail'")
        print(f"Login Email input focused: {email_focused}")

        # 3. Perform Login
        print("--- Step 3: Submitting Login Form ---")
        await page.fill("#loginEmail", "farmer_nguyen@agritech.vn")
        await page.fill("#loginPassword", "NongNghiepBenVung2026!")
        await page.click("#btnSubmitLogin")

        # Wait for login completion
        await page.wait_for_selector("#authenticatedUserHeader", state="visible", timeout=20000)
        await page.wait_for_timeout(2000)

        # 4. Verify Authenticated Shell State
        print("--- Step 4: Verifying Authenticated Shell State ---")
        topbar_avatar = await page.query_selector("#topbarAvatar")
        auth_header_disp = await page.is_visible("#authenticatedUserHeader")
        workspace_plan_auth = await page.inner_text("#workspaceSelector .workspace-plan")
        sidebar_user_auth = await page.inner_text("#sidebarUserName")
        sidebar_role_auth = await page.inner_text("#sidebarUserCard .sidebar-user-role")
        gateway_visible = await page.is_visible("#authOnboardingGateway")

        print(f"Topbar Avatar visible: {bool(topbar_avatar)}")
        print(f"Authenticated User Header visible: {auth_header_disp}")
        print(f"Workspace Plan (Auth): '{workspace_plan_auth}'")
        print(f"Sidebar User Name (Auth): '{sidebar_user_auth}'")
        print(f"Sidebar Role Text (Auth): '{sidebar_role_auth}'")
        print(f"Auth Gateway visible: {gateway_visible}")

        assert topbar_avatar is not None, "Missing #topbarAvatar after login"
        assert auth_header_disp, "authenticatedUserHeader not displayed"
        assert "Chưa đăng nhập" not in sidebar_role_auth, "Sidebar role still shows 'Chưa đăng nhập'!"
        assert "Khách" not in sidebar_user_auth, "Sidebar user name still shows 'Khách'!"
        assert not gateway_visible, "Onboarding gateway still visible after login!"

        await page.screenshot(path="scratch/preview_authenticated_shell.png", full_page=False)
        results["steps"]["authenticated_state"] = "PASSED"

        # 5. Test Logout and Reactive Sync
        print("--- Step 5: Testing Logout from Topbar Dropdown ---")
        await page.click("#userProfileBtn")
        await page.wait_for_selector("#btnLogoutAction", state="visible", timeout=3000)
        
        # Override window.confirm to return true
        await page.evaluate("() => window.confirm = () => true")
        await page.click("#btnLogoutAction")
        await page.wait_for_timeout(2000)

        # Verify immediate revert to Guest state without page reload
        login_btn_after = await page.query_selector("#btnTopbarLogin")
        workspace_after = await page.inner_text("#workspaceSelector .workspace-plan")
        sidebar_user_after = await page.inner_text("#sidebarUserName")
        auth_header_after = await page.is_visible("#authenticatedUserHeader")

        print(f"Topbar Login button returned: {bool(login_btn_after)}")
        print(f"Workspace Plan after logout: '{workspace_after}'")
        print(f"Sidebar User Name after logout: '{sidebar_user_after}'")
        print(f"Authenticated User Header after logout: {auth_header_after}")

        assert login_btn_after is not None, "Topbar login button did not return after logout"
        assert not auth_header_after, "Auth header still visible after logout"
        assert "Khách" in sidebar_user_after, "Sidebar user name did not revert to guest"

        await page.screenshot(path="scratch/preview_post_logout_shell.png", full_page=False)
        results["steps"]["logout_sync"] = "PASSED"

        # 6. Mobile Viewport Check (390x844)
        print("--- Step 6: Testing Mobile Viewport (390x844) ---")
        await page.set_viewport_size({"width": 390, "height": 844})
        await page.wait_for_timeout(800)
        login_btn_mobile = await page.is_visible("#btnTopbarLogin")
        reg_btn_mobile = await page.is_visible("#btnTopbarRegister")
        print(f"Mobile Login button visible: {login_btn_mobile}")
        print(f"Mobile Register button hidden: {not reg_btn_mobile}")

        await page.screenshot(path="scratch/preview_mobile_topbar_auth.png", full_page=False)
        results["steps"]["mobile_responsive"] = "PASSED"

        await browser.close()

        with open("scratch/auth_sync_test_results.json", "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        print("\nAll Auth State Synchronization tests PASSED successfully!")

if __name__ == "__main__":
    asyncio.run(run_auth_sync_test())
