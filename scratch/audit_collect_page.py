import sys
import os
import json
import asyncio
from playwright.async_api import async_playwright

sys.stdout.reconfigure(encoding='utf-8')

def get_oidc_token():
    if os.path.exists(".env.local"):
        with open(".env.local", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("VERCEL_OIDC_TOKEN="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None

async def audit():
    token = get_oidc_token()
    urls = [
        ("preview", "https://gari-team-ghmogzx3n-bui11.vercel.app"),
        ("prod", "https://gari-team.vercel.app")
    ]

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)

        for env_name, base_url in urls:
            collect_url = f"{base_url}/frontend2/collect.html"
            print(f"\n=======================================================")
            print(f"AUDITING {env_name.upper()} (AUTHENTICATED): {collect_url}")
            print(f"=======================================================")
            context = await browser.new_context(
                viewport={"width": 1280, "height": 900},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            page = await context.new_page()

            async def handle_route(route):
                headers = route.request.headers.copy()
                if "vercel.app" in route.request.url and token:
                    headers["x-vercel-trusted-oidc-idp-token"] = token
                await route.continue_(headers=headers)

            await page.route("**/*", handle_route)

            console_msgs = []
            failed_reqs = []
            page.on("console", lambda m: console_msgs.append(f"[{m.type}]: {m.text}"))
            page.on("requestfailed", lambda r: failed_reqs.append(f"{r.method} {r.url} -> {r.failure}"))
            page.on("response", lambda resp: print(f"HTTP {resp.status} - {resp.request.method} {resp.url}") if resp.status >= 400 else None)

            # Step 1: Login
            print(f"[*] Logging in as farmer_nguyen@agritech.vn...")
            login_resp = await context.request.post(
                f"{base_url}/api/v1/auth/login",
                headers={"Content-Type": "application/json", "x-vercel-trusted-oidc-idp-token": token or ""},
                data={"email": "farmer_nguyen@agritech.vn", "password": "NongNghiepBenVung2026!"}
            )
            print(f"[+] Login status: {login_resp.status}")

            # Step 2: Navigate to collect.html
            print(f"[*] Navigating to {collect_url}...")
            try:
                resp = await page.goto(collect_url, wait_until="networkidle", timeout=30000)
                print(f"Page loaded, status: {resp.status if resp else 'No resp'}, Final URL: {page.url}")
            except Exception as e:
                print(f"Page load error: {e}")

            await page.wait_for_timeout(3000)

            # Take desktop screenshot
            ss_path = f"scratch/audit_collect_{env_name}_authenticated.png"
            await page.screenshot(path=ss_path, full_page=True)
            print(f"Saved screenshot: {ss_path}")

            # Check crop readiness cards
            cards = await page.query_selector_all(".readiness-card")
            print(f"Found {len(cards)} .readiness-card elements")
            skeletons = await page.query_selector_all(".readiness-card .skeleton")
            print(f"Found {len(skeletons)} skeleton elements inside cards")

            # Check readiness text content
            for i, c in enumerate(cards):
                txt = await c.inner_text()
                print(f"  Card {i+1}: {txt.replace('\n', ' | ')}")

            # Check sidebar & header
            sidebar = await page.query_selector(".sidebar")
            topbar = await page.query_selector(".topbar")
            print(f"Sidebar present: {sidebar is not None}, Topbar present: {topbar is not None}")

            # Check table rows
            rows = await page.query_selector_all("#fieldTableBody tr")
            print(f"Found {len(rows)} table rows in #fieldTableBody")
            for r in rows[:3]:
                txt = await r.inner_text()
                print(f"  Row: {txt.replace('\n', ' | ')}")

            print("\nConsole logs:")
            for msg in console_msgs:
                print("  ", msg)

            print("\nFailed requests:")
            for fr in failed_reqs:
                print("  ", fr)

            await context.close()

        await browser.close()

if __name__ == "__main__":
    asyncio.run(audit())
