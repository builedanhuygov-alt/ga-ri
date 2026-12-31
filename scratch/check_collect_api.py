import sys
import os
import json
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
    "http://127.0.0.1:8000/api/field/inventory",
    "https://phpbb-unlike-territories-attempting.trycloudflare.com/api/field/inventory",
    "https://gari-team-ghmogzx3n-bui11.vercel.app/api/field/inventory",
    "https://gari-team.vercel.app/api/field/inventory"
]

for url in urls:
    print(f"\n--- Testing: {url} ---")
    headers = {}
    if "vercel.app" in url and token:
        headers["x-vercel-trusted-oidc-idp-token"] = token
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = resp.read().decode('utf-8')
            print(f"Status: {resp.status}")
            print(f"Data: {data[:200]}...")
    except urllib.error.HTTPError as e:
        print(f"HTTPError {e.code}: {e.read().decode('utf-8')[:200]}")
    except Exception as e:
        print(f"Error: {e}")

img_url = "https://gari-team-ghmogzx3n-bui11.vercel.app/api/field/image/field_1793374087037_1a78f2_coffee.jpg"
print(f"\n--- Testing Image: {img_url} ---")
headers = {}
if token:
    headers["x-vercel-trusted-oidc-idp-token"] = token
req = urllib.request.Request(img_url, headers=headers)
try:
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = resp.read()
        print(f"Status: {resp.status}, Content-Type: {resp.headers.get('content-type')}, Length: {len(data)}")
except Exception as e:
    print(f"Image load error: {e}")
