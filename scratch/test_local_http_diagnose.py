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

req = urllib.request.Request("http://127.0.0.1:8000/api/plant/diagnose", data=body, method="POST")
req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
req.add_header("x-gari-trusted-guest", "guest-recovery-test-001")

try:
    with urllib.request.urlopen(req) as resp:
        print("HTTP Status:", resp.status)
        data = json.loads(resp.read().decode())
        print("Response status:", data.get("status"))
        print("Crop:", data.get("crop"))
        print("Prediction:", data.get("prediction"))
        print("Confidence:", data.get("confidence"))
        print("Confidence Percent:", data.get("confidence_percent"))
        print("Regions count:", len(data.get("regions", [])))
        print("Validation:", data.get("validation"))
except urllib.error.HTTPError as e:
    print("HTTP Error:", e.code, e.read().decode())
