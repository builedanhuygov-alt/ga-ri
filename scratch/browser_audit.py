import asyncio
from playwright.async_api import async_playwright

async def run():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1280, "height": 800})
        page = await context.new_page()

        failed_requests = []
        all_requests = []
        console_logs = []

        page.on("console", lambda msg: console_logs.append(f"[{msg.type}] {msg.text}"))
        
        def handle_response(response):
            all_requests.append({
                "url": response.url,
                "status": response.status,
                "content_type": response.headers.get("content-type", "")
            })
            if response.status >= 400:
                failed_requests.append({
                    "url": response.url,
                    "status": response.status,
                    "content_type": response.headers.get("content-type", "")
                })

        page.on("response", handle_response)

        print("Navigating to https://gari-team.vercel.app/ ...")
        resp = await page.goto("https://gari-team.vercel.app/", wait_until="networkidle", timeout=30000)
        print(f"Main page status: {resp.status}")

        await page.screenshot(path="scratch/production_broken_before.png", full_page=True)
        print("Saved screenshot to scratch/production_broken_before.png")

        print("\n=== FAILED REQUESTS (>= 400) ===")
        for req in failed_requests:
            print(f"Status {req['status']} [{req['content_type']}] -> {req['url']}")

        print("\n=== CONSOLE LOGS ===")
        for log in console_logs:
            print(log)

        await browser.close()

if __name__ == "__main__":
    asyncio.run(run())
