import asyncio, os, json
from playwright.async_api import async_playwright

def get_oidc_token():
    if os.path.exists(".env.local"):
        with open(".env.local", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("VERCEL_OIDC_TOKEN="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None

async def audit_single_route(context, token, name, url, is_mobile=False):
    page = await context.new_page()
    failed = []
    asset_responses = []
    console_errors = []

    # Scope protection bypass header strictly to vercel.app
    async def handle_route(route):
        headers = route.request.headers.copy()
        if "vercel.app" in route.request.url and token:
            headers["x-vercel-trusted-oidc-idp-token"] = token
        await route.continue_(headers=headers)

    await page.route("**/*", handle_route)

    def on_response(res):
        u = res.url
        ct = res.headers.get("content-type", "")
        # Track assets
        if any(ext in u for ext in [".css", ".js", ".jpg", ".jpeg", ".png", ".svg", ".woff", ".woff2"]):
            asset_responses.append((res.status, ct, u))
        # Track 404/500 asset failures
        if res.status >= 400:
            failed.append((res.status, ct, u))

    def on_console(msg):
        if msg.type == "error":
            console_errors.append(msg.text)

    page.on("response", on_response)
    page.on("console", on_console)

    print(f"\n==========================================")
    print(f"AUDITING [{name}] -> {url} (mobile={is_mobile})")
    res = await page.goto(url, wait_until="networkidle", timeout=25000)
    print(f"Page response status: {res.status}")

    screenshot_name = f"scratch/{name}.png"
    await page.screenshot(path=screenshot_name, full_page=True)
    print(f"Screenshot saved: {screenshot_name}")

    print(f"Asset responses count: {len(asset_responses)}")
    css_js_img_failures = []
    for s, ct, u in asset_responses:
        print(f"  [ASSET {s}] {ct:35} -> {u}")
        if s >= 400:
            css_js_img_failures.append((s, ct, u))

    print(f"Failed requests count: {len(failed)}")
    for s, ct, u in failed:
        print(f"  [FAIL {s}] {ct} -> {u}")

    print(f"Console errors count: {len(console_errors)}")
    for e in console_errors:
        print(f"  [CONSOLE ERR] {e}")

    await page.close()
    return {
        "name": name,
        "url": url,
        "status": res.status,
        "assets_count": len(asset_responses),
        "asset_failures": css_js_img_failures,
        "all_failures": failed,
        "console_errors": console_errors
    }

async def main():
    token = get_oidc_token()
    if not token:
        print("ERROR: VERCEL_OIDC_TOKEN not found in .env.local")
        return

    base = "https://gari-team-etrashoyi-bui11.vercel.app"

    routes_desktop = [
        ("preview_home_root", f"{base}/"),
        ("preview_home_fe2", f"{base}/frontend2/"),
        ("preview_login_fe2", f"{base}/frontend2/login"),
        ("preview_register_fe2", f"{base}/frontend2/register"),
        ("preview_predict_fe2", f"{base}/frontend2/predict"),
        ("preview_login_root", f"{base}/login"),
        ("preview_register_root", f"{base}/register"),
        ("preview_predict_root", f"{base}/predict")
    ]

    results = []

    async with async_playwright() as p:
        # Desktop run
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1280, "height": 800})
        for name, url in routes_desktop:
            r = await audit_single_route(context, token, name, url, is_mobile=False)
            results.append(r)
        await browser.close()

        # Mobile run
        browser_m = await p.chromium.launch(headless=True)
        context_m = await browser_m.new_context(
            viewport={"width": 390, "height": 844},
            user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
            is_mobile=True,
            has_touch=True
        )
        r_m = await audit_single_route(context_m, token, "preview_home_mobile", f"{base}/", is_mobile=True)
        results.append(r_m)
        r_m_predict = await audit_single_route(context_m, token, "preview_predict_mobile", f"{base}/predict", is_mobile=True)
        results.append(r_m_predict)
        await browser_m.close()

    with open("scratch/preview_audit_summary.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print("\n" + "=" * 60)
    print("ALL ROUTES AUDITED ON LIVE PREVIEW SUCCESSFULLY!")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(main())
