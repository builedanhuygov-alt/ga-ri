import sys
import os
import requests
import json

sys.stdout.reconfigure(encoding='utf-8')

token = ""
if os.path.exists(".env.local"):
    with open(".env.local", "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("VERCEL_OIDC_TOKEN="):
                token = line.split("=", 1)[1].strip().strip('"').strip("'")

urls = [
    ("Local", "http://127.0.0.1:8000"),
    ("Preview", "https://gari-team-ghmogzx3n-bui11.vercel.app")
]

for name, base_url in urls:
    print(f"\n=======================================================")
    print(f"TESTING QUOTA AS LOGGED IN USER ON: {name} ({base_url})")
    print(f"=======================================================")
    s = requests.Session()
    headers = {}
    if token and "vercel.app" in base_url:
        headers["x-vercel-trusted-oidc-idp-token"] = token
    
    # Login
    login_res = s.post(
        f"{base_url}/api/v1/auth/login",
        json={"email": "farmer_nguyen@agritech.vn", "password": "NongNghiepBenVung2026!"},
        headers=headers
    )
    print("Login status:", login_res.status_code)
    login_data = login_res.json() if login_res.status_code == 200 else {}
    print("Login cookies:", s.cookies.get_dict())
    
    auth_token = login_data.get("token") or login_data.get("access_token")
    if auth_token:
        headers["Authorization"] = f"Bearer {auth_token}"

    # Get Quota
    quota_res = s.get(f"{base_url}/api/user/quota", headers=headers)
    print("Quota status:", quota_res.status_code)
    if quota_res.status_code == 200:
        q = quota_res.json()
        print("User:", q.get("user", {}).get("email") if q.get("user") else "None (Anonymous)")
        print("Quota payload:", json.dumps(q.get("quota"), indent=2, ensure_ascii=False))
    else:
        print("Quota error:", quota_res.text)
