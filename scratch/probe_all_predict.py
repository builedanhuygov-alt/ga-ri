import urllib.request
import ssl

ctx = ssl.create_default_context()
base = "https://gari-team.vercel.app"

paths = [
    "/api/predict",
    "/predict",
    "/api/diagnose",
    "/api/plant/diagnose",
    "/api/plant/identify",
    "/api/plant/supported-crops",
    "/api/v1/auth/me",
]

for p in paths:
    url = base + p
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Probe/1.0"}, method="POST")
        with urllib.request.urlopen(req, context=ctx, timeout=10) as resp:
            print(f"POST {p:25s} -> {resp.status} {resp.read().decode('utf-8')[:120]}")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8")
        print(f"POST {p:25s} -> {e.code} {body[:150]}")
    except Exception as exc:
        print(f"POST {p:25s} -> ERR {exc}")
