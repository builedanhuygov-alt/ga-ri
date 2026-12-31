"""
Test predict endpoint end-to-end with TestClient to verify idempotency HIT on retry
"""
import sys
import os
import io
import json

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.stdout.reconfigure(encoding="utf-8")

TEST_WORKER_KEY = "test_gari_worker_secret_key_3_5h_2_secure_token_123"
os.environ["GARI_WORKER_SECRET_KEY"] = TEST_WORKER_KEY
os.environ["APP_ENV"] = "test"

from api_server import app
from starlette.testclient import TestClient
from PIL import Image

client = TestClient(app)

# Create small valid test JPEG
buf = io.BytesIO()
img = Image.new("RGB", (224, 224), color=(60, 140, 60))
img.save(buf, format="JPEG")
jpeg_bytes = buf.getvalue()

headers = {
    "X-Gari-Worker-Key": TEST_WORKER_KEY,
    "X-Idempotency-Key": "e2e-test-key-001",
    "X-Gari-Trusted-Guest": "guest-e2e-user-777"
}

print("1. Sending first request...")
res1 = client.post(
    "/api/plant/diagnose",
    headers=headers,
    files={"image": ("leaf.jpg", jpeg_bytes, "image/jpeg")},
    data={"crop": "tomato"}
)
print(f"Response 1 status: {res1.status_code}")
data1 = res1.json()
print("Response 1 keys:", list(data1.keys())[:8])
print("Response 1 quota:", data1.get("quota"))

print("\n2. Sending second request with same X-Idempotency-Key...")
res2 = client.post(
    "/api/plant/diagnose",
    headers=headers,
    files={"image": ("leaf.jpg", jpeg_bytes, "image/jpeg")},
    data={"crop": "tomato"}
)
print(f"Response 2 status: {res2.status_code}")
print(f"Response 2 X-Idempotency-Status: {res2.headers.get('X-Idempotency-Status')}")
data2 = res2.json()
print(f"Response 2 idempotent_replay: {data2.get('idempotent_replay')}")
print("Response 2 quota:", data2.get("quota"))

assert res2.headers.get("X-Idempotency-Status") == "HIT", "Expected HIT on retry!"
assert data2.get("idempotent_replay") is True, "Expected idempotent_replay: True!"
assert data1.get("quota", {}).get("used_count") == data2.get("quota", {}).get("used_count"), "Quota used_count must NOT change!"
print("\n>>> End-to-End Idempotency Verification: 100% SUCCESS <<<")
