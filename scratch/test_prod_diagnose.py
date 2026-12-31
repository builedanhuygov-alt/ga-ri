import urllib.request
import json
from pathlib import Path

leaf_path = Path("test_leaf.jpg")
with open(leaf_path, "rb") as f:
    img_bytes = f.read()

boundary = "----WebKitFormBoundary7MA4YWxkTrZu0gW"
parts = []
parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"crop\"\r\n\r\nTomato\r\n".encode())
parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"test_leaf.jpg\"\r\nContent-Type: image/jpeg\r\n\r\n".encode())
parts.append(img_bytes)
parts.append(f"\r\n--{boundary}--\r\n".encode())

body = b"".join(parts)

endpoints = [
    "https://gari-team.vercel.app/api/plant/diagnose",
    "https://gari-team.vercel.app/api/predict",
    "https://gari-team.vercel.app/predict"
]

for ep in endpoints:
    print(f"\nTesting endpoint: {ep}")
    req = urllib.request.Request(ep, data=body, method="POST")
    req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            print(f"  HTTP Status: {resp.status}")
            data = json.loads(resp.read().decode())
            print(f"  Status: {data.get('status')}")
            print(f"  Crop: {data.get('crop')}")
            print(f"  Prediction: {data.get('prediction')}")
            print(f"  Confidence: {data.get('confidence_percent')}%")
            print(f"  Regions: {len(data.get('regions', []))}")
    except urllib.error.HTTPError as e:
        print(f"  HTTP Error: {e.code} {e.read().decode()[:200]}")
    except Exception as e:
        print(f"  Exception: {e}")
