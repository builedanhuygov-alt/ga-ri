import asyncio
from playwright.async_api import async_playwright

async def audit_route(page, route_name, url):
    failed = []
    console_errors = []
    
    def on_response(res):
        if res.status >= 400:
            failed.append((res.status, res.headers.get("content-type", ""), res.url))
            
    def on_console(msg):
        if msg.type == "error":
            console_errors.append(msg.text)
            
    page.on("response", on_response)
    page.on("console", on_console)
    
    print(f"\n==========================================")
    print(f"Auditing {route_name}: {url}")
    res = await page.goto(url, wait_until="networkidle", timeout=25000)
    print(f"Page response: {res.status}")
    
    screenshot_file = f"scratch/{route_name}_broken_before.png"
    await page.screenshot(path=screenshot_file, full_page=True)
    print(f"Saved screenshot: {screenshot_file}")
    
    print(f"Failed requests count: {len(failed)}")
    for status, ct, u in failed:
        print(f"  [{status}] {ct} -> {u}")
        
    print(f"Console errors count: {len(console_errors)}")
    for err in console_errors:
        print(f"  ERR: {err}")

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1280, "height": 800})
        
        routes = [
            ("home", "https://gari-team.vercel.app/"),
            ("login", "https://gari-team.vercel.app/login"),
            ("register", "https://gari-team.vercel.app/register"),
            ("predict", "https://gari-team.vercel.app/predict")
        ]
        
        for name, url in routes:
            page = await context.new_page()
            try:
                await audit_route(page, name, url)
            except Exception as e:
                print(f"Error on {name}: {e}")
            finally:
                await page.close()
                
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
