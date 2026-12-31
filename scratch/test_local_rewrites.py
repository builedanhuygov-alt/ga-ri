import http.server
import socketserver
import threading
import urllib.parse
import os
import mimetypes
import asyncio
from playwright.async_api import async_playwright

PORT = 9999
BASE_DIR = os.path.abspath(".")

class VercelSimHandler(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        parsed = urllib.parse.urlparse(path)
        p = parsed.path
        
        # Static rewrite rule
        if p.startswith("/static/frontend2/"):
            rel = p.replace("/static/frontend2/", "frontend2/")
            return os.path.join(BASE_DIR, rel.replace("/", os.sep))
            
        # Clean URLs / deep link rules
        if p == "/" or p == "/frontend2" or p == "/frontend2/":
            return os.path.join(BASE_DIR, "frontend2", "index.html")
            
        routes_map = {
            "/login": "frontend2/login.html",
            "/register": "frontend2/register.html",
            "/predict": "frontend2/predict.html",
            "/crops": "frontend2/crops.html",
            "/farms": "frontend2/farms.html",
            "/calendar": "frontend2/calendar.html",
            "/risk": "frontend2/risk.html",
            "/reports": "frontend2/reports.html",
            "/organization": "frontend2/organization.html",
            "/pricing": "frontend2/pricing.html",
            "/support": "frontend2/support.html",
            "/settings": "frontend2/settings.html",
            "/api-docs": "frontend2/api-docs.html",
            "/terms-of-service": "frontend2/terms-of-service.html",
            "/privacy-policy": "frontend2/privacy-policy.html",
            "/refund-policy": "frontend2/refund-policy.html",
            "/cookie-policy": "frontend2/cookie-policy.html",
            "/host": "frontend2/host.html",
            "/host-login": "frontend2/host-login.html",
            "/expert": "frontend2/expert-portal.html"
        }
        
        if p in routes_map:
            return os.path.join(BASE_DIR, routes_map[p].replace("/", os.sep))
            
        if p.startswith("/frontend2/"):
            sub = p.replace("/frontend2/", "")
            if not os.path.splitext(sub)[1]:
                html_candidate = os.path.join(BASE_DIR, "frontend2", sub + ".html")
                if os.path.exists(html_candidate):
                    return html_candidate
            return os.path.join(BASE_DIR, "frontend2", sub.replace("/", os.sep))
            
        return super().translate_path(path)

    def guess_type(self, path):
        if path.endswith(".css"):
            return "text/css"
        if path.endswith(".js"):
            return "application/javascript"
        return super().guess_type(path)

    def log_message(self, format, *args):
        pass

def run_server():
    with socketserver.TCPServer(("127.0.0.1", PORT), VercelSimHandler) as httpd:
        httpd.serve_forever()

async def capture_views():
    t = threading.Thread(target=run_server, daemon=True)
    t.start()
    await asyncio.sleep(0.5)
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1280, "height": 800})
        
        routes = [
            ("home", f"http://127.0.0.1:{PORT}/"),
            ("login", f"http://127.0.0.1:{PORT}/login"),
            ("register", f"http://127.0.0.1:{PORT}/register"),
            ("predict", f"http://127.0.0.1:{PORT}/predict")
        ]
        
        for name, url in routes:
            page = await context.new_page()
            failed = []
            page.on("response", lambda r: failed.append((r.status, r.url)) if r.status >= 400 else None)
            
            print(f"Testing {name} at {url}")
            await page.goto(url, wait_until="networkidle")
            out_img = f"scratch/{name}_preview_fixed.png"
            await page.screenshot(path=out_img, full_page=True)
            print(f"  -> Screenshot saved to {out_img}")
            print(f"  -> Failed requests count: {len(failed)}")
            await page.close()
            
        await browser.close()

if __name__ == "__main__":
    asyncio.run(capture_views())
