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

tunnel_url_file = Path("logs/gari_tunnel_url.txt")
if tunnel_url_file.exists():
    tunnel_url = tunnel_url_file.read_text(encoding="ascii").strip()
else:
    tunnel_url = "http://127.0.0.1:8000"
req = urllib.request.Request(f"{tunnel_url}/api/plant/diagnose", data=body, method="POST")
req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
req.add_header("x-gari-trusted-guest", "guest-tunnel-test-002")

try:
    with urllib.request.urlopen(req, timeout=20) as resp:
        print("Tunnel Diagnose HTTP Status:", resp.status)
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
