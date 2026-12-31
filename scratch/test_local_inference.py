import sys
import os
import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

# Set test environment
os.environ["APP_ENV"] = "test"
os.environ["GARI_WORKER_SECRET_KEY"] = "dev_worker_secret_test_key_phase_3_5h_4"

import gari_config
gari_config.GARI_WORKER_SECRET_KEY = "dev_worker_secret_test_key_phase_3_5h_4"

import api_server
from fastapi.testclient import TestClient

client = TestClient(api_server.app)

leaf_path = ROOT_DIR / "test_leaf.jpg"
print(f"Leaf image exists: {leaf_path.exists()} (size: {leaf_path.stat().st_size} bytes)")

with open(leaf_path, "rb") as f:
    img_bytes = f.read()

headers = {
    "X-Gari-Worker-Key": "dev_worker_secret_test_key_phase_3_5h_4",
    "X-Gari-Trusted-Guest": "test-guest-uuid-12345",
}

print("\n--- Testing POST /api/plant/diagnose directly on FastAPI ---")
try:
    response = client.post(
        "/api/plant/diagnose",
        files={"image": ("leaf.jpg", img_bytes, "image/jpeg")},
        data={"crop": "Tomato"},
        headers=headers
    )
    print("Status code:", response.status_code)
    print("Content-Type:", response.headers.get("content-type"))
    resp_json = response.json()
    print("Response JSON keys:", list(resp_json.keys()))
    if "validation" in resp_json:
        print("Validation:", resp_json["validation"])
    if "prediction" in resp_json:
        print("Prediction:", resp_json.get("prediction"))
    if "confidence" in resp_json:
        print("Confidence:", resp_json.get("confidence"))
    if "crop" in resp_json:
        print("Crop:", resp_json.get("crop"))
    print("\nFull Response (truncated):", json.dumps(resp_json, indent=2, ensure_ascii=False)[:600])
except Exception as e:
    import traceback
    print("Exception during direct test:")
    traceback.print_exc()
