import urllib.request
import json
import ssl

ctx = ssl.create_default_context()

endpoints = [
    "/api/health",
    "/api/ready",
    "/api/plant/supported-crops",
    "/api/plant/diagnose",
]

base_url = "https://gari-team.vercel.app"

for ep in endpoints:
    url = base_url + ep
    print(f"\n--- GET {url} ---")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "GariProbe/1.0"})
        with urllib.request.urlopen(req, context=ctx, timeout=10) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            print(f"Status: {resp.status}")
            print(f"Content-Type: {resp.headers.get('Content-Type')}")
            print(f"Body: {body[:300]}")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        print(f"HTTPError: {e.code} {e.reason}")
        print(f"Content-Type: {e.headers.get('Content-Type')}")
        print(f"Body: {body[:300]}")
    except Exception as exc:
        print(f"Exception: {exc}")
