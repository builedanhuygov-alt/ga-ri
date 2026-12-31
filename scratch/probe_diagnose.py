import urllib.request
import uuid
import json
from pathlib import Path

leaf_path = Path("tests/fixtures/test_leaf.jpg")
if not leaf_path.exists():
    leaf_path = Path("test_leaf.jpg")
image_bytes = leaf_path.read_bytes()
boundary = "----WebKitFormBoundary" + uuid.uuid4().hex[:16]

body = bytearray()
body.extend(f"--{boundary}\r\n".encode("utf-8"))
body.extend(b'Content-Disposition: form-data; name="image"; filename="leaf.jpg"\r\n')
body.extend(b"Content-Type: image/jpeg\r\n\r\n")
body.extend(image_bytes)
body.extend(b"\r\n")
body.extend(f"--{boundary}--\r\n".encode("utf-8"))

headers = {
    "Content-Type": f"multipart/form-data; boundary={boundary}",
    "x-vercel-protection-bypass": "LxMSx4cRj4xigvgAHaRxtC5HBgs8pSjX",
    "User-Agent": "Gari-Probe/1.0"
}

req = urllib.request.Request("https://gari-team-fnrxgfcsv-bui11.vercel.app/api/plant/diagnose", data=bytes(body), headers=headers, method="POST")
try:
    with urllib.request.urlopen(req) as resp:
        print("STATUS:", resp.status)
        print("BODY:", resp.read().decode("utf-8"))
except urllib.error.HTTPError as e:
    print("ERR_STATUS:", e.code)
    print("ERR_BODY:", e.read().decode("utf-8"))
