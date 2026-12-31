import sys
import os
import urllib.request
import urllib.error

sys.stdout.reconfigure(encoding='utf-8')

token = ""
if os.path.exists(".env.local"):
    with open(".env.local", "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("VERCEL_OIDC_TOKEN="):
                token = line.split("=", 1)[1].strip().strip('"').strip("'")

urls = [
    ("Local", "http://127.0.0.1:8000/api/user/quota"),
    ("Tunnel", "https://phpbb-unlike-territories-attempting.trycloudflare.com/api/user/quota"),
    ("Preview", "https://gari-team-ghmogzx3n-bui11.vercel.app/api/user/quota"),
    ("Production", "https://gari-team.vercel.app/api/user/quota")
]

for name, url in urls:
    headers = {}
    if "vercel.app" in url and token:
        headers["x-vercel-trusted-oidc-idp-token"] = token
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            print(f"[{name}] Status: {resp.status} - Body: {resp.read().decode('utf-8')[:250]}")
    except urllib.error.HTTPError as e:
        print(f"[{name}] HTTPError {e.code} - Body: {e.read().decode('utf-8')[:250]}")
    except Exception as e:
        print(f"[{name}] Error: {e}")
