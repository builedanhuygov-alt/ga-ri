import sys
import json
import sqlite3
import secrets
from datetime import datetime, timezone, timedelta
import requests

sys.stdout.reconfigure(encoding='utf-8')

# Create a valid test session for user 1
conn = sqlite3.connect('database/disease_detector.db')
cursor = conn.cursor()
token = secrets.token_hex(24)
expires_at = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
cursor.execute("INSERT INTO user_sessions (token, user_id, expires_at) VALUES (?, 1, ?)", (token, expires_at))
conn.commit()
conn.close()

url = "http://127.0.0.1:8000/api/plant/diagnose"
image_path = "frontend2/images/voucher_thpt_nhd_banner.jpg"

with open(image_path, "rb") as f:
    files = {"image": ("leaf.jpg", f, "image/jpeg")}
    data = {"mode": "auto_standard"}
    headers = {
        "Authorization": f"Bearer {token}",
        "X-Client-Id": "test_sre_probe"
    }
    resp = requests.post(url, files=files, data=data, headers=headers, timeout=30)

print(f"Status: {resp.status_code}")
print(f"Body: {resp.text}")
try:
    res_json = resp.json()
    print("Response JSON summary:")
    print(f"  success: {res_json.get('success')}")
    print(f"  crop: {res_json.get('crop')}")
    print(f"  crop_name_vi: {res_json.get('crop_name_vi')}")
    print(f"  disease: {res_json.get('disease')}")
    print(f"  disease_name_vi: {res_json.get('disease_name_vi')}")
    print(f"  confidence: {res_json.get('confidence')}")
    print(f"  validation: {res_json.get('validation')}")
    print(f"  localization: {res_json.get('localization', {}).get('status')}")
    print(f"  quota remaining: {res_json.get('quota', {}).get('remaining')}")
except Exception as e:
    print(f"Error parsing JSON: {e}")
    print(resp.text[:500])
