import sys
from pathlib import Path
import io
import time
import uuid
import json
import asyncio
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent.parent))

from api_server import app
import gari_b2b
import gari_database
import gari_idempotency
from fastapi.testclient import TestClient

client = TestClient(app)

print("=" * 60)
print("STARTING COMPREHENSIVE GARI API CONTRACT & BYPASS AUDIT")
print("=" * 60)

# 1. Setup isolated test data & API key for B2B testing
import hashlib

def setup_test_b2b_key():
    with gari_b2b._B2B_LOCK:
        with gari_b2b.get_db_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT id FROM users LIMIT 1")
            user_row = cur.fetchone()
            if user_row:
                user_id = user_row[0]
            else:
                cur.execute("INSERT INTO users (email, full_name, password_hash) VALUES ('test_admin@gari.vn', 'Admin Test', 'hash123')")
                user_id = cur.lastrowid

            cur.execute("SELECT id FROM organizations WHERE slug = 'audit_test_org'")
            row = cur.fetchone()
            if row:
                org_id = row[0]
            else:
                cur.execute("""
                    INSERT INTO organizations (name, slug, owner_id, plan_id, status)
                    VALUES ('Audit Test Org', 'audit_test_org', ?, 'enterprise', 'active')
                """, (user_id,))
                org_id = cur.lastrowid
            
            raw_key = f"gari_live_{uuid.uuid4().hex}"
            prefix = raw_key[:12]
            key_hash = hashlib.sha256(raw_key.strip().encode("utf-8")).hexdigest()
            cur.execute("""
                INSERT INTO api_keys (organization_id, created_by_user_id, key_name, key_prefix, key_hash, is_active)
                VALUES (?, ?, 'Audit Key', ?, ?, 1)
            """, (org_id, user_id, prefix, key_hash))
            conn.commit()
            return org_id, raw_key

org_id, b2b_key = setup_test_b2b_key()
print(f"[SETUP] Created B2B test org={org_id} with key={b2b_key[:12]}...")

# Prepare images
img_leaf = Image.new("RGB", (256, 256), color=(34, 139, 34))
buf = io.BytesIO()
img_leaf.save(buf, format="JPEG")
leaf_bytes = buf.getvalue()

img_non_leaf = Image.new("RGB", (256, 256), color=(20, 20, 20))
buf = io.BytesIO()
img_non_leaf.save(buf, format="JPEG")
non_leaf_bytes = buf.getvalue()

# Record initial baseline count of diagnoses in SQLite to ensure zero leakage
with gari_database.get_connection() as conn:
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM diagnoses WHERE crop_id = 'coffee'")
    baseline_coffee_count = cur.fetchone()[0]

results_matrix = []

def record_test(name, endpoint, crop, expected_status, res_status, is_verified, disease_id, recs, quota_deducted, test_type="API integration"):
    success = (
        (res_status in (200, 422, 400)) and
        (is_verified is False if expected_status == "REJECTED_OR_UNVERIFIED" else True) and
        (disease_id is None if expected_status == "REJECTED_OR_UNVERIFIED" else disease_id is not None) and
        (len(recs) == 0 if expected_status == "REJECTED_OR_UNVERIFIED" else True) and
        (quota_deducted is False if expected_status == "REJECTED_OR_UNVERIFIED" else True)
    )
    results_matrix.append({
        "name": name,
        "endpoint": endpoint,
        "crop": crop,
        "http_status": res_status,
        "is_verified": is_verified,
        "disease_id": disease_id,
        "recommendations_count": len(recs),
        "quota_deducted": quota_deducted,
        "passed": success,
        "test_type": test_type
    })
    status_str = "PASS" if success else "FAIL"
    print(f"[{status_str}] {name} ({endpoint}, crop={crop}) -> HTTP {res_status}, is_verified={is_verified}, quota={quota_deducted}")

# --- TASK 1: TEST ALL 4 DIAGNOSIS ENDPOINTS ACROSS INPUT VARIANTS ---
endpoints = ["/api/plant/diagnose", "/api/predict", "/predict"]

test_scenarios = [
    ("Missing crop parameter", None, leaf_bytes),
    ("Invalid unknown crop", "unknown_banana_crop", leaf_bytes),
    ("Unsupported crop durian", "durian", leaf_bytes),
    ("Unsupported crop chili", "chili", leaf_bytes),
    ("Unverified crop coffee", "coffee", leaf_bytes),
    ("Unverified crop black_pepper", "black_pepper", leaf_bytes),
    ("Unverified crop rice", "rice", leaf_bytes),
    ("Non-leaf optical rejection", "coffee", non_leaf_bytes)
]

for ep in endpoints:
    for desc, crop_val, img_data in test_scenarios:
        t_id = f"audit_{uuid.uuid4().hex[:8]}"
        idem_token = f"idem_{uuid.uuid4().hex}"
        data = {}
        if crop_val is not None:
            data["crop"] = crop_val
        files = {"image": ("test.jpg", img_data, "image/jpeg")}
        resp = client.post(ep, data=data, files=files, headers={"X-Client-Identifier": t_id, "X-Idempotency-Key": idem_token})
        res_json = resp.json()
        record_test(
            name=f"{desc} on {ep}",
            endpoint=ep,
            crop=crop_val,
            expected_status="REJECTED_OR_UNVERIFIED",
            res_status=resp.status_code,
            is_verified=res_json.get("is_verified"),
            disease_id=res_json.get("disease_id"),
            recs=res_json.get("recommendations", []),
            quota_deducted=res_json.get("quota_deducted"),
            test_type="API integration"
        )

# B2B Endpoint /api/v1/diagnose
for desc, crop_val, img_data in test_scenarios:
    data = {}
    if crop_val is not None:
        data["crop"] = crop_val
    files = {"image": ("test.jpg", img_data, "image/jpeg")}
    headers = {"X-Gari-API-Key": b2b_key, "X-Idempotency-Key": f"b2b_{uuid.uuid4().hex}"}
    resp = client.post("/api/v1/diagnose", data=data, files=files, headers=headers)
    res_json = resp.json()
    record_test(
        name=f"B2B: {desc}",
        endpoint="/api/v1/diagnose",
        crop=crop_val,
        expected_status="REJECTED_OR_UNVERIFIED",
        res_status=resp.status_code,
        is_verified=res_json.get("is_verified"),
        disease_id=res_json.get("disease_id"),
        recs=res_json.get("recommendations", []),
        quota_deducted=res_json.get("quota_deducted"),
        test_type="API integration"
    )

# --- TASK 4: QUOTA AND HISTORY INTEGRITY TESTS ---
print("\n--- Running Task 4: Quota & History Integrity Tests ---")

# 4.1 Duplicate Idempotency Key Replay Test
t_id = f"idem_test_{uuid.uuid4().hex[:8]}"
idem_key = f"key_{uuid.uuid4().hex[:12]}"
files1 = {"image": ("test.jpg", leaf_bytes, "image/jpeg")}
resp1 = client.post("/api/plant/diagnose", data={"crop": "coffee"}, files=files1, headers={"X-Client-Identifier": t_id, "X-Idempotency-Key": idem_key})
assert resp1.status_code == 200
data1 = resp1.json()

# Replay exact same request with same idempotency key
files2 = {"image": ("test.jpg", leaf_bytes, "image/jpeg")}
resp2 = client.post("/api/plant/diagnose", data={"crop": "coffee"}, files=files2, headers={"X-Client-Identifier": t_id, "X-Idempotency-Key": idem_key})
assert resp2.status_code == 200
data2 = resp2.json()
assert data2.get("idempotent_replay") is True
assert data2.get("quota_deducted") is False
print("[PASS] Duplicate Idempotency Replay: Returns cached unverified result, quota_deducted=False")

# 4.2 Different Payload Reused Idempotency Key (RFC 9110 Mismatch)
files3 = {"image": ("test.jpg", non_leaf_bytes, "image/jpeg")}
resp3 = client.post("/api/plant/diagnose", data={"crop": "coffee"}, files=files3, headers={"X-Client-Identifier": t_id, "X-Idempotency-Key": idem_key})
assert resp3.status_code == 422
print("[PASS] Payload Mismatch Rejection (RFC 9110): HTTP 422 Unprocessable Entity")

# 4.3 Concurrent Requests Test via AsyncClient on same Event Loop
import httpx

async def run_async_concurrent():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as ac:
        tasks = []
        for i in range(5):
            c_id = f"concurrent_user_{uuid.uuid4().hex[:6]}"
            c_idem = f"idem_concurrent_{uuid.uuid4().hex}"
            f = {"image": (f"test_{i}.jpg", leaf_bytes, "image/jpeg")}
            tasks.append(ac.post(
                "/api/plant/diagnose",
                data={"crop": "coffee"},
                files=f,
                headers={"X-Client-Identifier": c_id, "X-Idempotency-Key": c_idem}
            ))
        responses = await asyncio.gather(*tasks)
        return [(r.status_code, r.json()) for r in responses]

concurrent_results = asyncio.run(run_async_concurrent())

for sc, js in concurrent_results:
    assert sc in (200, 503), f"Expected 200 or 503, got {sc}: {js}"
    if sc == 200:
        assert js.get("quota_deducted") is False, "Quota must not be deducted"
        assert js.get("is_verified") is False, "is_verified must be False"
    elif sc == 503:
        assert js.get("quota_deducted", False) is False, "Quota must not be deducted on 503"
print("[PASS] 5 Concurrent requests: Either safely admitted with zero quota or throttled via bounded queue (HTTP 503) with zero quota")

# 4.4 History Integrity Check in SQLite
with gari_database.get_connection() as conn:
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM diagnoses WHERE crop_id = 'coffee'")
    final_coffee_count = cur.fetchone()[0]
    delta = final_coffee_count - baseline_coffee_count
    print(f"[PASS] Confirmed coffee diagnoses in history: baseline={baseline_coffee_count}, final={final_coffee_count}, delta={delta} (must be 0 new rows)")
    assert delta == 0, f"Leakage detected! {delta} new unverified diagnoses were saved to database"

# Save all results to scratch for report generation
with open(Path(__file__).parent / "final_audit_results.json", "w", encoding="utf-8") as f:
    json.dump({
        "total_tests": len(results_matrix),
        "passed_tests": sum(1 for r in results_matrix if r["passed"]),
        "results": results_matrix
    }, f, indent=2, ensure_ascii=False)

print("\n" + "=" * 60)
print(f"AUDIT COMPLETE: {sum(1 for r in results_matrix if r['passed'])}/{len(results_matrix)} TESTS PASSED")
print("=" * 60)
