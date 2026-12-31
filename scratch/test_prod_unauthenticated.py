import json
import os
import sys

# Ensure UTF-8 stdout
sys.stdout.reconfigure(encoding='utf-8')

from playwright.sync_api import sync_playwright

BASE_URL = "https://gari-team.vercel.app"
ARTIFACT_DIR = r"C:\Users\danhu\.gemini\antigravity\brain\4932f102-fc7b-495e-bd8b-3bd2a472b2db"
os.makedirs(ARTIFACT_DIR, exist_ok=True)

ROUTES_TO_TEST = [
    {"name": "prod_home_root", "path": "/", "is_mobile": False},
    {"name": "prod_home_fe2", "path": "/frontend2/", "is_mobile": False},
    {"name": "prod_login_root", "path": "/login", "is_mobile": False},
    {"name": "prod_login_fe2", "path": "/frontend2/login", "is_mobile": False},
    {"name": "prod_register_root", "path": "/register", "is_mobile": False},
    {"name": "prod_register_fe2", "path": "/frontend2/register", "is_mobile": False},
    {"name": "prod_predict_root", "path": "/predict", "is_mobile": False},
    {"name": "prod_predict_fe2", "path": "/frontend2/predict", "is_mobile": False},
    {"name": "prod_home_mobile", "path": "/", "is_mobile": True},
    {"name": "prod_predict_mobile", "path": "/predict", "is_mobile": True},
]

def main():
    print("=" * 70)
    print("GARI PRODUCTION PLAYWRIGHT AUDIT (UNAUTHENTICATED PUBLIC ACCESS)")
    print(f"Target URL: {BASE_URL}")
    print("=" * 70)

    summary = {
        "baseUrl": BASE_URL,
        "routes": {},
        "all_assets": [],
        "static_assets": [],
        "static_failed_assets": [],
        "api_failed_requests": [],
        "console_errors": [],
        "passed": True
    }

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        for route in ROUTES_TO_TEST:
            route_name = route["name"]
            route_path = route["path"]
            is_mobile = route["is_mobile"]
            target_url = f"{BASE_URL}{route_path}"

            print(f"\n[Testing] {route_name}: {target_url} (Mobile={is_mobile})")

            if is_mobile:
                context = browser.new_context(
                    viewport={"width": 390, "height": 844},
                    user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 16_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.5 Mobile/15E148 Safari/604.1"
                )
            else:
                context = browser.new_context(
                    viewport={"width": 1440, "height": 900}
                )

            page = context.new_page()

            page_console_errors = []
            page_assets = []
            page_static_failed = []
            page_api_failed = []

            def on_console(msg):
                if msg.type in ["error"]:
                    page_console_errors.append(msg.text)

            def on_response(response):
                url = response.url
                status = response.status
                ct = response.headers.get("content-type", "")
                entry = {
                    "url": url,
                    "status": status,
                    "content_type": ct,
                    "route": route_path
                }
                page_assets.append(entry)

                # Differentiate between static assets and dynamic API requests
                is_static = any(ext in url for ext in [".css", ".js", ".png", ".jpg", ".jpeg", ".svg", ".woff", ".woff2", "/static/"])
                if status >= 400:
                    if is_static:
                        page_static_failed.append(entry)
                        print(f"  [STATIC FAILED {status}]: {url} ({ct})")
                    else:
                        page_api_failed.append(entry)

            page.on("console", on_console)
            page.on("response", on_response)

            try:
                main_resp = page.goto(target_url, wait_until="networkidle", timeout=30000)
                main_status = main_resp.status if main_resp else None
                main_ct = main_resp.headers.get("content-type", "") if main_resp else ""

                page.wait_for_timeout(2000)

                title = page.title()

                screenshot_path = os.path.join(ARTIFACT_DIR, f"{route_name}.png")
                page.screenshot(path=screenshot_path, full_page=False)

                route_result = {
                    "url": target_url,
                    "main_status": main_status,
                    "main_content_type": main_ct,
                    "title": title,
                    "screenshot": screenshot_path,
                    "total_requests": len(page_assets),
                    "static_failed_count": len(page_static_failed),
                    "api_failed_count": len(page_api_failed),
                    "console_errors_count": len(page_console_errors)
                }

                summary["routes"][route_name] = route_result
                summary["all_assets"].extend(page_assets)
                summary["static_failed_assets"].extend(page_static_failed)
                summary["api_failed_requests"].extend(page_api_failed)
                summary["console_errors"].extend(page_console_errors)

                print(f"  Main Status: {main_status} | Title: {title}")
                print(f"  Requests: {len(page_assets)} total | Static Failures: {len(page_static_failed)}")
                print(f"  Screenshot: {screenshot_path}")

            except Exception as e:
                print(f"  [ERROR]: {e}")
                summary["passed"] = False
                summary["routes"][route_name] = {"error": str(e)}

            finally:
                context.close()

        browser.close()

    summary_file = os.path.join(ARTIFACT_DIR, "prod_playwright_summary.json")
    with open(summary_file, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print("\n" + "=" * 70)
    print(f"Audit completed. Summary written to: {summary_file}")
    print(f"Total STATIC asset failures across all routes: {len(summary['static_failed_assets'])}")
    print("=" * 70)

if __name__ == "__main__":
    main()
