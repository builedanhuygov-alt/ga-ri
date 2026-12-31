import asyncio, os
from playwright.async_api import async_playwright

def get_oidc_token():
    if os.path.exists(".env.local"):
        with open(".env.local", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("VERCEL_OIDC_TOKEN="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None

async def audit_route(context, token, route_name, url):
    page = await context.new_page()
    failed = []
    console_errors = []
    asset_responses = []

    # Scope Vercel protection header only to vercel.app
    async def handle_route(route):
        headers = route.request.headers.copy()
        if "vercel.app" in route.request.url and token:
            headers["x-vercel-trusted-oidc-idp-token"] = token
        await route.continue_(headers=headers)

    await page.route("**/*", handle_route)

    def on_response(res):
        u = res.url
        ct = res.headers.get("content-type", "")
        if any(ext in u for ext in [".css", ".js", ".jpg", ".jpeg", ".png", ".svg", ".woff", ".woff2"]):
            asset_responses.append((res.status, ct, u))
        if res.status >= 400:
            failed.append((res.status, ct, u))

    def on_console(msg):
        if msg.type == "error":
            console_errors.append(msg.text)

    page.on("response", on_response)
    page.on("console", on_console)

    print(f"\n==========================================")
    print(f"Auditing Preview {route_name}: {url}")
    res = await page.goto(url, wait_until="networkidle", timeout=25000)
    print(f"Page HTTP response: {res.status}")

    screenshot_file = f"scratch/{route_name}_preview_fixed.png"
    await page.screenshot(path=screenshot_file, full_page=True)
    print(f"Saved screenshot: {screenshot_file}")

    print(f"Asset responses count: {len(asset_responses)}")
    for status, ct, u in asset_responses:
        print(f"  [ASSET {status}] {ct:35} -> {u}")

    print(f"Failed requests count: {len(failed)}")
    for status, ct, u in failed:
        print(f"  [FAILED {status}] {ct} -> {u}")

    print(f"Console errors count: {len(console_errors)}")
    for err in console_errors:
        print(f"  ERR: {err}")

    await page.close()

async def main():
    token = get_oidc_token()
    if token:
        print("Loaded VERCEL_OIDC_TOKEN for origin-scoped preview bypass.")
    else:
        print("Warning: VERCEL_OIDC_TOKEN not found.")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1280, "height": 800})

        base = "https://gari-team-pp77di3y6-bui11.vercel.app"
        routes = [
            ("home", f"{base}/"),
            ("login", f"{base}/login"),
            ("register", f"{base}/register"),
            ("predict", f"{base}/predict")
        ]

        for name, url in routes:
            try:
                await audit_route(context, token, name, url)
            except Exception as e:
                print(f"Error on {name}: {e}")

        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
