import urllib.request
import urllib.parse
import ssl
import mimetypes
import uuid

ctx = ssl.create_default_context()
url = "https://gari-team.vercel.app/api/plant/diagnose"

boundary = f"----WebKitFormBoundary{uuid.uuid4().hex}"

# Create a small dummy image (1x1 jpeg or real leaf image if available)
img_bytes = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00`\x00`\x00\x00\xff\xdb\x00C\x00\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t\x08\n\x0c\x14\r\x0c\x0b\x0b\x0c\x19\x12\x13\x0f\x14\x1d\x1a\x1f\x1e\x1d\x1a\x1c\x1c $.' \",#\x1c\x1c(7),01444\x1f'9=82<.342\xff\xc0\x00\x0b\x08\x00\x01\x00\x01\x01\x01\x11\x00\xff\xc4\x00\x1f\x00\x00\x01\x05\x01\x01\x01\x01\x01\x01\x00\x00\x00\x00\x00\x00\x00\x00\x01\x02\x03\x04\x05\x06\x07\x08\t\n\x0b\xff\xda\x00\x08\x01\x01\x00\x00?\x00\xbf\x00\xff\xd9"

body = (
    f"--{boundary}\r\n"
    f'Content-Disposition: form-data; name="image"; filename="leaf.jpg"\r\n'
    f"Content-Type: image/jpeg\r\n\r\n"
).encode("utf-8") + img_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")

req = urllib.request.Request(
    url,
    data=body,
    headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "*/*",
    },
    method="POST"
)

try:
    with urllib.request.urlopen(req, context=ctx, timeout=15) as resp:
        print("Status:", resp.status)
        print("Headers:", dict(resp.headers))
        content = resp.read().decode("utf-8", errors="replace")
        print("Body:", content[:500])
except urllib.error.HTTPError as e:
    print("HTTPError Status:", e.code)
    print("HTTPError Headers:", dict(e.headers))
    content = e.read().decode("utf-8", errors="replace")
    print("HTTPError Body:", content[:500])
except Exception as exc:
    print("Exception:", exc)
