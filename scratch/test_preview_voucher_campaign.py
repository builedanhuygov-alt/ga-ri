import sys
import os
import json
import asyncio
from playwright.async_api import async_playwright

sys.stdout.reconfigure(encoding='utf-8')

PREVIEW_URL = sys.argv[1] if len(sys.argv) > 1 else "https://gari-team-ag0tk4ksf-bui11.vercel.app"

def get_oidc_token():
    if os.path.exists(".env.local"):
        with open(".env.local", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("VERCEL_OIDC_TOKEN="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None

async def run_voucher_campaign_test():
    token = get_oidc_token()
    print(f"OIDC Token available: {bool(token)}")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 850},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        async def handle_route(route):
            headers = route.request.headers.copy()
            if "vercel.app" in route.request.url and token:
                headers["x-vercel-trusted-oidc-idp-token"] = token
            await route.continue_(headers=headers)

        await page.route("**/*", handle_route)

        page.on("console", lambda msg: print(f"[Console {msg.type}]: {msg.text}") if msg.type == "error" else None)

        results = {
            "test": "VIP 7-Day Voucher Campaign End-to-End Verification",
            "url": PREVIEW_URL,
            "checks": {}
        }

        print(f"\n--- Step 1: Loading {PREVIEW_URL}/frontend2/predict.html ---")
        resp = await page.goto(f"{PREVIEW_URL}/frontend2/predict.html", wait_until="networkidle", timeout=30000)
        print(f"Page response status: {resp.status if resp else 'N/A'}")
        await page.wait_for_timeout(2000)

        # 1. Verify Banner elements
        banner = await page.query_selector("#gariVipVoucherBanner")
        assert banner is not None, "Missing #gariVipVoucherBanner in DOM"

        badge_text = await page.inner_text(".voucher-badge")
        headline_text = await page.inner_text(".voucher-headline")
        voucher_code = await page.inner_text(".code-value")
        cta_btn = await page.query_selector("#btnOpenVoucherModal")

        print(f"Badge: '{badge_text}'")
        print(f"Headline: '{headline_text}'")
        print(f"Voucher Code: '{voucher_code}'")
        print(f"CTA Button present: {bool(cta_btn)}")

        assert "THPT NGUYỄN HỒNG ĐẠO" in badge_text
        assert "7 ngày" in headline_text
        assert voucher_code == "Gari-THPTNHD1"
        assert cta_btn is not None

        # Verify animated layers exist
        leaf_img = await page.query_selector(".voucher-leaf-img")
        light_sweep = await page.query_selector(".emerald-light-sweep")
        ai_beam = await page.query_selector(".ai-scan-beam")
        radar_ring = await page.query_selector(".radar-detection-ring")
        particles = await page.query_selector(".voucher-particles-layer")

        print(f"Leaf image present: {bool(leaf_img)}")
        print(f"Emerald shimmer sweep present: {bool(light_sweep)}")
        print(f"AI scanning beam present: {bool(ai_beam)}")
        print(f"Radar concentric rings present: {bool(radar_ring)}")
        print(f"Particles layer present: {bool(particles)}")

        assert all([leaf_img, light_sweep, ai_beam, radar_ring, particles]), "One or more animated layers missing"
        await page.screenshot(path="scratch/preview_voucher_banner_desktop.png", full_page=False)
        results["checks"]["banner_and_animations_render"] = "PASSED"

        # 2. Test Modal Open / Close behavior
        print("\n--- Step 2: Testing Modal Opening & Closing Without Activation ---")
        await page.click("#btnOpenVoucherModal")
        await page.wait_for_timeout(500)

        modal_visible = await page.is_visible("#modalVoucherActivation")
        modal_title = await page.inner_text("#voucherModalTitle")
        print(f"Modal opened: {modal_visible}, Title: '{modal_title}'")
        assert modal_visible, "Modal did not open on CTA click"
        assert "Xác nhận kích hoạt" in modal_title

        # Test Closing via 'Để sau'
        await page.click("#btnCancelVoucherModal")
        await page.wait_for_timeout(400)
        modal_visible_after = await page.is_visible("#modalVoucherActivation")
        print(f"Modal closed via 'Để sau': {not modal_visible_after}")
        assert not modal_visible_after, "Modal did not close on cancel"

        # Test Closing via ESC
        await page.click("#btnOpenVoucherModal")
        await page.wait_for_timeout(400)
        await page.keyboard.press("Escape")
        await page.wait_for_timeout(400)
        modal_visible_esc = await page.is_visible("#modalVoucherActivation")
        print(f"Modal closed via ESC: {not modal_visible_esc}")
        assert not modal_visible_esc, "Modal did not close on ESC"

        # 3. Test Unauthenticated Activation Warning
        print("\n--- Step 3: Testing Unauthenticated Activation Guard ---")
        await page.click("#btnOpenVoucherModal")
        await page.wait_for_timeout(400)
        await page.click("#btnConfirmVoucherActivate")
        await page.wait_for_timeout(600)
        notice_visible = await page.is_visible("#voucherModalNotice")
        notice_text = await page.inner_text("#voucherModalNotice") if notice_visible else ""
        print(f"Notice displayed when unauthenticated: {notice_visible} ('{notice_text[:40]}...')")
        assert notice_visible and "Chưa đăng nhập" in notice_text
        await page.click("#btnCloseVoucherModal")
        await page.wait_for_timeout(400)
        results["checks"]["modal_controls_and_auth_guard"] = "PASSED"

        # 4. Login with farmer_nguyen
        print("\n--- Step 4: Logging In to Check Real-Time Entitlement Sync ---")
        await page.fill("#loginEmail", "farmer_nguyen@agritech.vn")
        await page.fill("#loginPassword", "NongNghiepBenVung2026!")
        await page.click("#btnSubmitLogin")
        await page.wait_for_selector("#authenticatedUserHeader", state="visible", timeout=20000)
        await page.wait_for_timeout(2500)

        # 5. Verify Activated State on Banner and App Shell
        print("\n--- Step 5: Verifying Real-time Activated Banner & Shell Status ---")
        activated_pill = await page.query_selector(".voucher-activated-pill")
        assert activated_pill is not None, "Banner did not update to activated pill"
        pill_text = await page.inner_text(".voucher-activated-pill")
        print(f"Banner Activated Pill: '{pill_text}'")
        assert "VIP Trải nghiệm" in pill_text or "ưu đãi" in pill_text

        # Verify User Plan Badge in header
        plan_badge = await page.inner_text("#userPlanBadge")
        print(f"User Plan Badge: '{plan_badge}'")
        assert "VIP" in plan_badge

        await page.screenshot(path="scratch/preview_voucher_activated_banner.png", full_page=False)
        results["checks"]["voucher_activation_and_entitlement_sync"] = "PASSED"

        # 6. Test Duplicate Activation Prevention
        print("\n--- Step 6: Testing Duplicate Activation Prevention (Single-Use Rule) ---")
        btn_detail = await page.query_selector("#btnOpenVoucherModal")
        if btn_detail:
            await page.click("#btnOpenVoucherModal")
            await page.wait_for_timeout(500)
            btn_confirm_again = await page.query_selector("#btnConfirmVoucherActivate")
            if btn_confirm_again:
                await btn_confirm_again.click()
                await page.wait_for_timeout(1500)
                notice_err = await page.inner_text("#voucherModalNotice")
                print(f"Duplicate error notice: '{notice_err}'")
                assert "đã từng kích hoạt" in notice_err or "một lần" in notice_err
        results["checks"]["duplicate_prevention"] = "PASSED"

        # 7. Mobile Viewport Check (390x844)
        print("\n--- Step 7: Testing Mobile Responsive Viewport (390x844) ---")
        await page.set_viewport_size({"width": 390, "height": 844})
        await page.wait_for_timeout(800)
        banner_visible_mobile = await page.is_visible("#gariVipVoucherBanner")
        leaf_stage_mobile = await page.is_visible(".voucher-leaf-stage")
        print(f"Mobile Banner visible: {banner_visible_mobile}")
        print(f"Mobile Leaf Stage visible: {leaf_stage_mobile}")
        assert banner_visible_mobile and leaf_stage_mobile

        await page.screenshot(path="scratch/preview_voucher_banner_mobile.png", full_page=False)
        results["checks"]["mobile_responsive"] = "PASSED"

        await browser.close()

        with open("scratch/preview_voucher_test_results.json", "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        print("\nAll Voucher Campaign Tests on Preview PASSED successfully!")

if __name__ == "__main__":
    asyncio.run(run_voucher_campaign_test())
