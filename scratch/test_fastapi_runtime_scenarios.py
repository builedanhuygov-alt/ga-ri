import sys
sys.path.insert(0, ".")
import os
import io
import json
import uuid
from pathlib import Path
from PIL import Image
from fastapi.testclient import TestClient

log_dir = Path("GARI_API_RUNTIME_TEST_LOGS")
log_dir.mkdir(exist_ok=True)

import api_server
from api_server import app
import gari_model_lifecycle
import gari_idempotency
import gari_quota

client = TestClient(app)

def save_log(filename, title, req_method, req_path, req_headers, req_body_desc, status_code, res_headers, res_body):
    content = f"""SCENARIO: {title}
REQUEST:
{req_method} {req_path} HTTP/1.1
Host: 127.0.0.1:8000
"""
    for k, v in req_headers.items():
        content += f"{k}: {v}\n"
    content += f"\n[PAYLOAD: {req_body_desc}]\n\n"
    content += f"RESPONSE:\nHTTP/1.1 {status_code}\n"
    for k, v in res_headers.items():
        content += f"{k}: {v}\n"
    content += f"\nBODY:\n{res_body}\n"
    
    with open(log_dir / filename, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Logged {filename} (HTTP {status_code})")

# Load a valid test image
valid_img_path = Path("tests/fixtures/test_leaf.jpg")
with open(valid_img_path, "rb") as f:
    valid_img_bytes = f.read()

# --- SCENARIO 01: QUEUE SATURATION ---
print("\n--- Running Scenario 01: Queue Saturation ---")
orig_waiters = api_server._INFERENCE_QUEUE_WAITERS
api_server._INFERENCE_QUEUE_WAITERS = api_server.MAX_INFERENCE_QUEUE_DEPTH + 1

headers = {
    "X-Gari-Trusted-Guest": f"gstqsat{uuid.uuid4().hex[:6]}",
    "X-Idempotency-Key": f"idem-q-sat-{uuid.uuid4().hex[:6]}"
}
files = {"image": ("test_leaf.jpg", valid_img_bytes, "image/jpeg")}
data = {"crop": "Tomato", "mode": "fast"}

res = client.post("/api/predict", headers=headers, files=files, data=data)
api_server._INFERENCE_QUEUE_WAITERS = orig_waiters

save_log(
    "01_queue_saturated.log",
    "01_QUEUE_SATURATED (MAX CONCURRENT JOBS REACHED)",
    "POST", "/api/predict", headers,
    "Valid Leaf Image (6,109 bytes), Crop: Tomato",
    res.status_code, dict(res.headers), res.text
)

# --- SCENARIO 02: MEMORY PRESSURE ADMISSION REJECTION ---
print("\n--- Running Scenario 02: Memory Pressure Admission Rejection ---")
orig_rss_func = gari_model_lifecycle.get_current_rss_mb
gari_model_lifecycle.get_current_rss_mb = lambda: 2850.0

headers = {
    "X-Gari-Trusted-Guest": f"gstmemrej{uuid.uuid4().hex[:6]}",
    "X-Idempotency-Key": f"idem-mem-rej-{uuid.uuid4().hex[:6]}"
}
files = {"image": ("test_leaf.jpg", valid_img_bytes, "image/jpeg")}
data = {"crop": "Tomato", "mode": "fast"}

res = client.post("/api/predict", headers=headers, files=files, data=data)
gari_model_lifecycle.get_current_rss_mb = orig_rss_func

save_log(
    "02_memory_pressure_rejection.log",
    "02_MEMORY_PRESSURE_ADMISSION_REJECTED (> 2600 MB CEILING)",
    "POST", "/api/predict", headers,
    "Valid Leaf Image (6,109 bytes), Crop: Tomato",
    res.status_code, dict(res.headers), res.text
)

# --- SCENARIO 06: INVALID IMAGE PAYLOAD ---
print("\n--- Running Scenario 06: Invalid Image Payload ---")
headers = {
    "X-Gari-Trusted-Guest": f"gstinvimg{uuid.uuid4().hex[:6]}",
    "X-Idempotency-Key": f"idem-inv-img-{uuid.uuid4().hex[:6]}"
}
files = {"image": ("corrupted.jpg", b"NOT_A_VALID_IMAGE_BINARY_DATA_XYZ", "image/jpeg")}
data = {"crop": "Tomato", "mode": "fast"}

res = client.post("/api/predict", headers=headers, files=files, data=data)

save_log(
    "06_invalid_image.log",
    "06_INVALID_IMAGE_PAYLOAD (CORRUPTED / NON-IMAGE BYTES)",
    "POST", "/api/predict", headers,
    "Corrupted payload: b'NOT_A_VALID_IMAGE_BINARY_DATA_XYZ' (33 bytes)",
    res.status_code, dict(res.headers), res.text
)

# --- SCENARIO 07: OVERSIZED IMAGE ---
print("\n--- Running Scenario 07: Oversized Image ---")
headers = {
    "X-Gari-Trusted-Guest": f"gstoversize{uuid.uuid4().hex[:6]}",
    "X-Idempotency-Key": f"idem-oversized-{uuid.uuid4().hex[:6]}"
}
oversized_bytes = b"0" * (16 * 1024 * 1024)
files = {"image": ("giant_image.jpg", oversized_bytes, "image/jpeg")}
data = {"crop": "Tomato", "mode": "fast"}

res = client.post("/api/predict", headers=headers, files=files, data=data)

save_log(
    "07_oversized_image.log",
    "07_IMAGE_SIZE_EXCEEDED (> 15 MB LIMIT)",
    "POST", "/api/predict", headers,
    "Oversized file (16,777,216 bytes)",
    res.status_code, dict(res.headers), res.text
)

# --- SCENARIO 08: IDEMPOTENCY CONFLICT ---
print("\n--- Running Scenario 08: Idempotency Conflict ---")
guest_id_08 = f"gstconf{uuid.uuid4().hex[:6]}"
client_identifier_08 = f"guest_{guest_id_08}"
raw_idem_key_08 = f"conflict-key-{uuid.uuid4().hex[:6]}"
req_hash_08 = gari_idempotency.compute_normalized_request_hash(data=valid_img_bytes, crop="Tomato", mode="fast")

full_idem_key_08 = gari_idempotency.resolve_idempotency_key(
    client_identifier=client_identifier_08,
    raw_key=raw_idem_key_08
)

# Lock the key in PROCESSING state
gari_idempotency.begin_or_get_idempotency(
    idempotency_key=full_idem_key_08,
    client_identifier=client_identifier_08,
    user_id=None,
    request_hash=req_hash_08
)

headers = {
    "X-Gari-Trusted-Guest": guest_id_08,
    "X-Idempotency-Key": raw_idem_key_08
}
files = {"image": ("test_leaf.jpg", valid_img_bytes, "image/jpeg")}
data = {"crop": "Tomato", "mode": "fast"}

res = client.post("/api/predict", headers=headers, files=files, data=data)

save_log(
    "08_idempotency_conflict.log",
    "08_IDEMPOTENCY_CONFLICT (CONCURRENT IN-FLIGHT DUPLICATE)",
    "POST", "/api/predict", headers,
    "Valid Leaf Image with concurrent in-flight request lock",
    res.status_code, dict(res.headers), res.text
)

# --- SCENARIO 09: IDEMPOTENCY PAYLOAD MISMATCH ---
print("\n--- Running Scenario 09: Idempotency Payload Mismatch ---")
guest_id_09 = f"gstmism{uuid.uuid4().hex[:6]}"
client_identifier_09 = f"guest_{guest_id_09}"
raw_idem_key_09 = f"mismatch-key-{uuid.uuid4().hex[:6]}"
hash_dummy_09 = "1111111111111111111111111111111111111111111111111111111111111111"

full_idem_key_09 = gari_idempotency.resolve_idempotency_key(
    client_identifier=client_identifier_09,
    raw_key=raw_idem_key_09
)

# Claim key with conflicting dummy hash
gari_idempotency.begin_or_get_idempotency(
    idempotency_key=full_idem_key_09,
    client_identifier=client_identifier_09,
    user_id=None,
    request_hash=hash_dummy_09
)

headers = {
    "X-Gari-Trusted-Guest": guest_id_09,
    "X-Idempotency-Key": raw_idem_key_09
}
files = {"image": ("test_leaf.jpg", valid_img_bytes, "image/jpeg")}
data = {"crop": "Tomato", "mode": "fast"}

res = client.post("/api/predict", headers=headers, files=files, data=data)

save_log(
    "09_idempotency_payload_mismatch.log",
    "09_IDEMPOTENCY_PAYLOAD_MISMATCH (REUSING KEY WITH DIFFERENT PAYLOAD)",
    "POST", "/api/predict", headers,
    "Reusing X-Idempotency-Key with conflicting image hash",
    res.status_code, dict(res.headers), res.text
)

# --- SCENARIO 10: QUOTA EXHAUSTED ---
print("\n--- Running Scenario 10: Quota Exhausted ---")
orig_preflight = gari_quota.check_quota_pre_flight
gari_quota.check_quota_pre_flight = lambda *args, **kwargs: (False, {
    "can_diagnose": False,
    "can_classify": False,
    "remaining": 0,
    "used_count": 10,
    "quota_limit": 10,
    "is_vip": False,
    "role": "free_tier",
    "cycle_end_formatted": "2026-11-20 00:00:00 UTC",
    "resets_in_human": "12 phút",
    "exhausted_message_vi": "Bạn đã sử dụng hết hạn mức chẩn đoán miễn phí trong ngày (10/10 lượt). Hạn mức sẽ tự động đặt lại sau 12 phút."
})

headers = {
    "X-Gari-Trusted-Guest": f"gstexh{uuid.uuid4().hex[:6]}",
    "X-Idempotency-Key": f"idem-exh-{uuid.uuid4().hex[:6]}"
}
files = {"image": ("test_leaf.jpg", valid_img_bytes, "image/jpeg")}
data = {"crop": "Tomato", "mode": "fast"}

res = client.post("/api/predict", headers=headers, files=files, data=data)
gari_quota.check_quota_pre_flight = orig_preflight

save_log(
    "10_quota_exhausted.log",
    "10_QUOTA_EXHAUSTED (FREE TIER DAILY LIMIT REACHED)",
    "POST", "/api/predict", headers,
    "Valid Leaf Image, Quota remaining: 0 / 10",
    res.status_code, dict(res.headers), res.text
)

# --- SCENARIO 11: LOW-QUALITY / NON-LEAF IMAGE ---
print("\n--- Running Scenario 11: Low-Quality / Non-Leaf Image ---")
black_img = Image.new("RGB", (224, 224), color=(10, 10, 10))
black_buf = io.BytesIO()
black_img.save(black_buf, format="JPEG")
black_bytes = black_buf.getvalue()

headers = {
    "X-Gari-Trusted-Guest": f"gstlowqual{uuid.uuid4().hex[:6]}",
    "X-Idempotency-Key": f"idem-lowqual-{uuid.uuid4().hex[:6]}"
}
files = {"image": ("pure_black.jpg", black_bytes, "image/jpeg")}
data = {"crop": "Tomato", "mode": "fast"}

res = client.post("/api/predict", headers=headers, files=files, data=data)

save_log(
    "11_low_quality_image.log",
    "11_LOW_QUALITY_IMAGE (NON-LEAF / INSUFFICIENT GREEN RATIO)",
    "POST", "/api/predict", headers,
    "Pure black synthetic image (green_ratio = 0.000)",
    res.status_code, dict(res.headers), res.text
)

# --- SCENARIO 12: UNSUPPORTED CROP ---
print("\n--- Running Scenario 12: Unsupported Crop ---")
headers = {
    "X-Gari-Trusted-Guest": f"gstunsup{uuid.uuid4().hex[:6]}",
    "X-Idempotency-Key": f"idem-unsup-{uuid.uuid4().hex[:6]}"
}
files = {"image": ("test_leaf.jpg", valid_img_bytes, "image/jpeg")}
data = {"crop": "DragonFruitUnknownCrop", "mode": "fast"}

res = client.post("/api/predict", headers=headers, files=files, data=data)

save_log(
    "12_unsupported_crop.log",
    "12_UNSUPPORTED_CROP (UNCONFIGURED / UNRECOGNIZED CROP ID)",
    "POST", "/api/predict", headers,
    "Valid Leaf Image, Requested Crop: DragonFruitUnknownCrop",
    res.status_code, dict(res.headers), res.text
)

print("\nAll 9 FastAPI scenarios successfully executed and logged.")
