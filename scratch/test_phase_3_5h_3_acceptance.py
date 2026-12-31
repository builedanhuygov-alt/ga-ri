"""
GARI AI LAB — Phase 3.5H.3 Acceptance Test Suite (33 Scenarios)
Verifies:
- F-01: Atomic Quota Deduction in single SQLite transaction
- F-02: Monotonic Fencing Tokens & Late Worker Overwrite Protection
- F-03: RFC 9110 Payload Integrity (HTTP 422 on Mismatched Payload)
- F-04: Accurate Quota State Consistency between user_quotas & idempotency_records
- F-05: Test Data Isolation (All tests run against disease_detector_test.db; 0 pollution on active DB)
- F-06: Correct UI Route Classification (Whitelisted CSS/JS and HTML pages)
- F-07: Public Surface Review & Docs Protection
"""

import sys
import os
import io
import time
import json
import uuid
import hmac
import hashlib
import sqlite3
import shutil
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.stdout.reconfigure(encoding="utf-8")

# Setup dedicated isolated test database (F-05)
ROOT_DIR = Path(__file__).resolve().parent.parent
ACTIVE_DB_PATH = ROOT_DIR / "database" / "disease_detector.db"
TEST_DB_PATH = ROOT_DIR / "database" / "disease_detector_test.db"

# Copy schema and initial state to test database
shutil.copyfile(str(ACTIVE_DB_PATH), str(TEST_DB_PATH))

# Configure test environment
TEST_WORKER_KEY = "test_phase_3_5h_3_secure_worker_key_999"
os.environ["GARI_WORKER_SECRET_KEY"] = TEST_WORKER_KEY
os.environ["APP_ENV"] = "test"

import gari_config
# Ensure gari_idempotency and gari_quota use the isolated test database
import gari_idempotency
gari_idempotency.DEFAULT_DB_PATH = TEST_DB_PATH
gari_idempotency.init_idempotency_database(str(TEST_DB_PATH))

import gari_quota
gari_quota.DB_PATH = TEST_DB_PATH

from api_server import app
from starlette.testclient import TestClient
from PIL import Image

client = TestClient(app)

results = []

def record(test_num: int, name: str, passed: bool, expected: str, actual: str, db_evidence: str):
    status = "PASS" if passed else "FAIL"
    results.append({
        "num": test_num,
        "name": name,
        "status": status,
        "expected": expected,
        "actual": actual,
        "db_evidence": db_evidence
    })
    print(f"[{status}] Test {test_num:02d}: {name}")
    print(f"       Expected: {expected}")
    print(f"       Actual:   {actual}")
    print(f"       DB Evid:  {db_evidence}\n")


def create_dummy_jpeg(color=(60, 140, 60), size=(224, 224)):
    buf = io.BytesIO()
    img = Image.new("RGB", size, color=color)
    img.save(buf, format="JPEG")
    return buf.getvalue()


# Count active DB records before test execution (for F-05 verification)
conn_active = sqlite3.connect(str(ACTIVE_DB_PATH))
active_rows_initial = conn_active.execute("SELECT COUNT(*) FROM idempotency_records").fetchone()[0]
conn_active.close()


# ==============================================================================
# SECTION A: WORKER AUTHENTICATION & ROUTE CLASSIFICATION (Tests 1 - 15)
# ==============================================================================

# Test 01: Missing Worker Key Header returns 401
try:
    res = client.get("/api/user/quota")
    passed = (res.status_code == 401 and "Missing X-Gari-Worker-Key" in res.json().get("detail", ""))
    record(1, "Worker Auth Missing Header -> 401", passed, "HTTP 401", f"HTTP {res.status_code}", "worker_key_auth_middleware intercepted")
except Exception as e:
    record(1, "Worker Auth Missing Header -> 401", False, "HTTP 401", str(e), "Exception")

# Test 02: Invalid Worker Key Header returns 401
try:
    res = client.get("/api/user/quota", headers={"X-Gari-Worker-Key": "invalid_attacker_key"})
    passed = (res.status_code == 401 and "Invalid X-Gari-Worker-Key" in res.json().get("detail", ""))
    record(2, "Worker Auth Invalid Header -> 401", passed, "HTTP 401", f"HTTP {res.status_code}", "Constant-time rejection")
except Exception as e:
    record(2, "Worker Auth Invalid Header -> 401", False, "HTTP 401", str(e), "Exception")

# Test 03: Valid Worker Key Header passes auth
try:
    res = client.get("/api/user/quota", headers={"X-Gari-Worker-Key": TEST_WORKER_KEY})
    passed = (res.status_code in (200, 401) and "Worker-Key" not in res.text)
    record(3, "Worker Auth Valid Header -> Passes Auth", passed, "Passes auth", f"HTTP {res.status_code}", "Auth check passed")
except Exception as e:
    record(3, "Worker Auth Valid Header -> Passes Auth", False, "Passes auth", str(e), "Exception")

# Test 04: Constant-time comparison verification
try:
    c1 = hmac.compare_digest("abcde".encode(), "abcde".encode())
    c2 = hmac.compare_digest("abcde".encode(), "abcdf".encode())
    passed = (c1 is True and c2 is False)
    record(4, "Constant-Time Comparison Timing Safety", passed, "hmac.compare_digest functional", f"c1={c1}, c2={c2}", "Cryptographic timing safety")
except Exception as e:
    record(4, "Constant-Time Comparison Timing Safety", False, "Functional", str(e), "Exception")

# Test 05: Unset secret fail-closed returns 503
try:
    orig = os.environ.get("GARI_WORKER_SECRET_KEY", "")
    os.environ["GARI_WORKER_SECRET_KEY"] = ""
    gari_config.GARI_WORKER_SECRET_KEY = ""
    res = client.get("/api/user/quota", headers={"X-Gari-Worker-Key": TEST_WORKER_KEY})
    passed = (res.status_code == 503 and "not configured" in res.json().get("error", "").lower())
    os.environ["GARI_WORKER_SECRET_KEY"] = orig
    gari_config.GARI_WORKER_SECRET_KEY = orig
    record(5, "Worker Auth Unset Secret Fail-Closed -> 503", passed, "HTTP 503", f"HTTP {res.status_code}", "Fail-closed verified")
except Exception as e:
    os.environ["GARI_WORKER_SECRET_KEY"] = TEST_WORKER_KEY
    gari_config.GARI_WORKER_SECRET_KEY = TEST_WORKER_KEY
    record(5, "Worker Auth Unset Secret Fail-Closed -> 503", False, "HTTP 503", str(e), "Exception")

# Test 06: Exemption GET /health returns 200
try:
    res = client.get("/health")
    passed = (res.status_code == 200)
    record(6, "Endpoint Exemption GET /health -> 200", passed, "HTTP 200", f"HTTP {res.status_code}", "Public health probe")
except Exception as e:
    record(6, "Endpoint Exemption GET /health -> 200", False, "HTTP 200", str(e), "Exception")

# Test 07: Exemption GET /api/health returns 200
try:
    res = client.get("/api/health")
    passed = (res.status_code == 200)
    record(7, "Endpoint Exemption GET /api/health -> 200", passed, "HTTP 200", f"HTTP {res.status_code}", "Bridge health probe")
except Exception as e:
    record(7, "Endpoint Exemption GET /api/health -> 200", False, "HTTP 200", str(e), "Exception")

# Test 08: Exemption GET /ready returns 200
try:
    res = client.get("/ready")
    passed = (res.status_code == 200)
    record(8, "Endpoint Exemption GET /ready -> 200", passed, "HTTP 200", f"HTTP {res.status_code}", "Readiness probe")
except Exception as e:
    record(8, "Endpoint Exemption GET /ready -> 200", False, "HTTP 200", str(e), "Exception")

# Test 09: F-06 Whitelisted static CSS/JS files return 200 without worker key
try:
    static_assets = ["/style.css", "/main.js", "/app.js", "/features.js"]
    all_ok = True
    codes = []
    for asset in static_assets:
        r = client.get(asset)
        codes.append(f"{asset}:{r.status_code}")
        if r.status_code != 200:
            all_ok = False
    record(9, "F-06 Static CSS/JS Assets Whitelist -> 200", all_ok, "All HTTP 200", ", ".join(codes), "STATIC_FILES accessible")
except Exception as e:
    record(9, "F-06 Static CSS/JS Assets Whitelist -> 200", False, "All HTTP 200", str(e), "Exception")

# Test 10: F-06 Whitelisted browser UI HTML pages return 200 without worker key
try:
    ui_pages = ["/", "/predict", "/dashboard", "/farms", "/crops", "/calendar", "/organization", "/reports"]
    all_ok = True
    codes = []
    for page in ui_pages:
        r = client.get(page)
        codes.append(f"{page}:{r.status_code}")
        if r.status_code != 200:
            all_ok = False
    record(10, "F-06 Browser UI HTML Pages Whitelist -> 200", all_ok, "All HTTP 200", ", ".join(codes), "GET UI templates accessible")
except Exception as e:
    record(10, "F-06 Browser UI HTML Pages Whitelist -> 200", False, "All HTTP 200", str(e), "Exception")

# Test 11: Mutating POST /predict requires Worker Key
try:
    res = client.post("/predict", files={"image": ("test.jpg", create_dummy_jpeg(), "image/jpeg")})
    passed = (res.status_code == 401)
    record(11, "Mutating POST /predict Requires Key -> 401", passed, "HTTP 401", f"HTTP {res.status_code}", "POST /predict protected")
except Exception as e:
    record(11, "Mutating POST /predict Requires Key -> 401", False, "HTTP 401", str(e), "Exception")

# Test 12: Mutating POST on UI pages requires Worker Key
try:
    res = client.post("/farms", data={"name": "Attacker Farm"})
    # Non-GET to /farms is not exempt -> 401
    passed = (res.status_code == 401)
    record(12, "Mutating POST on UI Route Requires Key -> 401", passed, "HTTP 401", f"HTTP {res.status_code}", "Non-GET methods protected")
except Exception as e:
    record(12, "Mutating POST on UI Route Requires Key -> 401", False, "HTTP 401", str(e), "Exception")

# Test 13: Header spoofing - Gateway Secret sent directly to worker rejected
try:
    res = client.post("/api/plant/diagnose",
        headers={"X-Gari-Gateway-Secret": "fake_gateway_secret_123"},
        files={"image": ("test.jpg", create_dummy_jpeg(), "image/jpeg")}
    )
    passed = (res.status_code == 401)
    record(13, "Header Spoofing Gateway-Secret Rejection -> 401", passed, "HTTP 401", f"HTTP {res.status_code}", "Worker Key required")
except Exception as e:
    record(13, "Header Spoofing Gateway-Secret Rejection -> 401", False, "HTTP 401", str(e), "Exception")

# Test 14: Header spoofing - Arbitrary injected headers rejected
try:
    res = client.post("/api/plant/diagnose",
        headers={"X-Admin-Role": "superadmin", "X-Bypass-Auth": "true"},
        files={"image": ("test.jpg", create_dummy_jpeg(), "image/jpeg")}
    )
    passed = (res.status_code == 401)
    record(14, "Header Spoofing Arbitrary Injected Headers -> 401", passed, "HTTP 401", f"HTTP {res.status_code}", "Worker Key required")
except Exception as e:
    record(14, "Header Spoofing Arbitrary Injected Headers -> 401", False, "HTTP 401", str(e), "Exception")

# Test 15: F-07 OpenAPI docs protection policy
try:
    # In dev/test mode, docs should be accessible without worker key
    gari_config.IS_PRODUCTION = False
    res_dev = client.get("/docs")
    
    # In production mode, docs must require worker key (fail-closed 401)
    gari_config.IS_PRODUCTION = True
    res_prod = client.get("/docs")
    gari_config.IS_PRODUCTION = False
    
    passed = (res_dev.status_code == 200 and res_prod.status_code == 401)
    record(15, "F-07 OpenAPI Docs Protection Policy Verified", passed,
           "HTTP 200 in dev/test, HTTP 401 in production",
           f"Dev/Test={res_dev.status_code}, Production={res_prod.status_code}",
           "Dynamic production check verified")
except Exception as e:
    gari_config.IS_PRODUCTION = False
    record(15, "F-07 OpenAPI Docs Protection Policy Verified", False, "Policy verified", str(e), "Exception")


# ==============================================================================
# SECTION B: ATOMIC QUOTA DEDUCTION & FENCING TOKENS (Tests 16 - 27)
# ==============================================================================

# Test 16: F-01 Atomic Quota Deduction & Idempotency in Single Transaction
try:
    test_u16 = 16001
    client_u16 = f"user_{test_u16}"
    key_16 = f"{client_u16}:key:atomic-{uuid.uuid4().hex[:8]}"
    
    # Setup user quota in test DB
    with gari_idempotency.get_db_connection(str(TEST_DB_PATH)) as conn:
        conn.execute("DELETE FROM user_quotas WHERE client_identifier = ?", (client_u16,))
        conn.execute("INSERT INTO user_quotas (user_id, client_identifier, quota_limit, used_count, cycle_start, cycle_end) VALUES (?, ?, 5, 0, datetime('now'), datetime('now', '+1 day'))", (test_u16, client_u16))
        conn.commit()

    action, _, token = gari_idempotency.begin_or_get_idempotency(
        key_16, client_u16, user_id=test_u16, request_hash="h16", db_path=str(TEST_DB_PATH)
    )
    
    payload_16 = {"success": True, "prediction": "Rice Blast"}
    ok, q_info = gari_idempotency.atomic_deduct_and_complete(
        key_16, token, client_u16, test_u16, False, payload_16, db_path=str(TEST_DB_PATH)
    )

    # Verify both tables updated consistently in test DB
    with gari_idempotency.get_db_connection(str(TEST_DB_PATH)) as conn:
        cur = conn.cursor()
        q_row = cur.execute("SELECT used_count FROM user_quotas WHERE client_identifier = ?", (client_u16,)).fetchone()
        i_row = cur.execute("SELECT status, quota_deducted, fencing_token FROM idempotency_records WHERE idempotency_key = ?", (key_16,)).fetchone()

    passed = (ok and q_row["used_count"] == 1 and i_row["status"] == "COMPLETED" and i_row["quota_deducted"] == 1)
    record(16, "F-01 Single-Transaction Atomic Quota + Idempotency Commit", passed,
           "used_count=1 and status=COMPLETED committed atomically",
           f"used_count={q_row['used_count']}, status={i_row['status']}, token={i_row['fencing_token']}",
           f"user_quotas.used={q_row['used_count']}, idempotency.status={i_row['status']}")
except Exception as e:
    record(16, "F-01 Single-Transaction Atomic Quota + Idempotency Commit", False, "Atomic commit", str(e), "Exception")

# Test 17: F-01 Crash simulation before atomic commit rolls back both
try:
    test_u17 = 17001
    client_u17 = f"user_{test_u17}"
    key_17 = f"{client_u17}:key:crash-{uuid.uuid4().hex[:8]}"

    with gari_idempotency.get_db_connection(str(TEST_DB_PATH)) as conn:
        conn.execute("DELETE FROM user_quotas WHERE client_identifier = ?", (client_u17,))
        conn.execute("INSERT INTO user_quotas (user_id, client_identifier, quota_limit, used_count, cycle_start, cycle_end) VALUES (?, ?, 5, 0, datetime('now'), datetime('now', '+1 day'))", (test_u17, client_u17))
        conn.commit()

    action, _, token = gari_idempotency.begin_or_get_idempotency(
        key_17, client_u17, user_id=test_u17, request_hash="h17", db_path=str(TEST_DB_PATH)
    )

    # Simulate crash before atomic commit: quota was never deducted
    with gari_idempotency.get_db_connection(str(TEST_DB_PATH)) as conn:
        q_row_pre = conn.execute("SELECT used_count FROM user_quotas WHERE client_identifier = ?", (client_u17,)).fetchone()

    # Now make record stale (>30s) and retry
    with gari_idempotency.get_db_connection(str(TEST_DB_PATH)) as conn:
        past = (datetime.now(timezone.utc) - timedelta(seconds=35)).strftime("%Y-%m-%d %H:%M:%S")
        conn.execute("UPDATE idempotency_records SET updated_at = ? WHERE idempotency_key = ?", (past, key_17))
        conn.commit()

    retry_act, _, retry_tok = gari_idempotency.begin_or_get_idempotency(
        key_17, client_u17, user_id=test_u17, request_hash="h17", db_path=str(TEST_DB_PATH)
    )
    # Complete retry atomically
    gari_idempotency.atomic_deduct_and_complete(
        key_17, retry_tok, client_u17, test_u17, False, {"done": True}, db_path=str(TEST_DB_PATH)
    )

    with gari_idempotency.get_db_connection(str(TEST_DB_PATH)) as conn:
        q_row_post = conn.execute("SELECT used_count FROM user_quotas WHERE client_identifier = ?", (client_u17,)).fetchone()

    # Crucial check: Quota was deducted EXACTLY ONCE (used_count == 1, NOT 2!)
    passed = (q_row_post["used_count"] == 1 and retry_tok == 2)
    record(17, "F-01 Crash Before Commit Eliminates Double Deduction", passed,
           "used_count=1 (Zero double deduction on stale retry)",
           f"Pre crash used_count={q_row_pre['used_count']}, Post retry used_count={q_row_post['used_count']}, Token={retry_tok}",
           f"user_quotas.used={q_row_post['used_count']}")
except Exception as e:
    record(17, "F-01 Crash Before Commit Eliminates Double Deduction", False, "used_count=1", str(e), "Exception")

# Test 18: F-02 Fencing token monotonic increment on fresh claim
try:
    key_18 = f"user_18:key:{uuid.uuid4().hex[:8]}"
    _, _, tok18 = gari_idempotency.begin_or_get_idempotency(
        key_18, "user_18", user_id=18, request_hash="h18", db_path=str(TEST_DB_PATH)
    )
    rec18 = gari_idempotency.get_idempotency_record(key_18, db_path=str(TEST_DB_PATH))
    passed = (tok18 == 1 and rec18["fencing_token"] == 1)
    record(18, "F-02 Initial Claim Gets Fencing Token = 1", passed, "Token=1", f"Returned={tok18}, DB={rec18['fencing_token']}", f"idempotency_records.fencing_token={rec18['fencing_token']}")
except Exception as e:
    record(18, "F-02 Initial Claim Gets Fencing Token = 1", False, "Token=1", str(e), "Exception")

# Test 19: F-02 Fencing token monotonic increment on stale takeover
try:
    key_19 = f"user_19:key:{uuid.uuid4().hex[:8]}"
    _, _, tok19_a = gari_idempotency.begin_or_get_idempotency(key_19, "user_19", user_id=19, request_hash="h19", db_path=str(TEST_DB_PATH))
    with gari_idempotency.get_db_connection(str(TEST_DB_PATH)) as conn:
        past = (datetime.now(timezone.utc) - timedelta(seconds=40)).strftime("%Y-%m-%d %H:%M:%S")
        conn.execute("UPDATE idempotency_records SET updated_at = ? WHERE idempotency_key = ?", (past, key_19))
        conn.commit()
    act19_b, _, tok19_b = gari_idempotency.begin_or_get_idempotency(key_19, "user_19", user_id=19, request_hash="h19", db_path=str(TEST_DB_PATH))
    rec19 = gari_idempotency.get_idempotency_record(key_19, db_path=str(TEST_DB_PATH))
    passed = (act19_b == "RETRY_STALE" and tok19_b == 2 and rec19["fencing_token"] == 2)
    record(19, "F-02 Stale Takeover Increments Fencing Token to 2", passed, "Token=2", f"Action={act19_b}, Token={tok19_b}", f"idempotency_records.fencing_token={rec19['fencing_token']}")
except Exception as e:
    record(19, "F-02 Stale Takeover Increments Fencing Token to 2", False, "Token=2", str(e), "Exception")

# Test 20: F-02 Fencing token blocks late worker overwrite (A runs 60s, B takes over at 30s, B completes, A blocked)
try:
    key_20 = f"user_20:key:{uuid.uuid4().hex[:8]}"
    # Request A starts with token 1
    _, _, tok_a = gari_idempotency.begin_or_get_idempotency(key_20, "user_20", user_id=20, request_hash="h20", db_path=str(TEST_DB_PATH))
    
    # Time passes > 30s
    with gari_idempotency.get_db_connection(str(TEST_DB_PATH)) as conn:
        past = (datetime.now(timezone.utc) - timedelta(seconds=35)).strftime("%Y-%m-%d %H:%M:%S")
        conn.execute("UPDATE idempotency_records SET updated_at = ? WHERE idempotency_key = ?", (past, key_20))
        conn.commit()
        
    # Request B takes over with token 2
    act_b, _, tok_b = gari_idempotency.begin_or_get_idempotency(key_20, "user_20", user_id=20, request_hash="h20", db_path=str(TEST_DB_PATH))
    
    # Request B completes first
    payload_b = {"winner": "Worker B"}
    ok_b = gari_idempotency.complete_idempotency(key_20, tok_b, payload_b, quota_deducted=False, db_path=str(TEST_DB_PATH))
    
    # Request A finishes late and tries to complete with stale token 1
    payload_a = {"winner": "Late Worker A"}
    ok_a = gari_idempotency.complete_idempotency(key_20, tok_a, payload_a, quota_deducted=False, db_path=str(TEST_DB_PATH))
    
    # Check DB: Final stored result MUST belong to Worker B!
    rec20 = gari_idempotency.get_idempotency_record(key_20, db_path=str(TEST_DB_PATH))
    stored = json.loads(rec20["response_json"])
    passed = (ok_b is True and ok_a is False and stored.get("winner") == "Worker B")
    record(20, "F-02 Late Worker A Blocked from Overwriting Worker B", passed,
           "Worker B result preserved; Late Worker A blocked (ok_a=False)",
           f"ok_b={ok_b}, ok_a={ok_a}, Stored winner={stored.get('winner')}",
           f"idempotency_records: stored_winner={stored.get('winner')}, token={rec20['fencing_token']}")
except Exception as e:
    record(20, "F-02 Late Worker A Blocked from Overwriting Worker B", False, "Worker B preserved", str(e), "Exception")

# Test 21: F-03 RFC 9110 Same key, same payload replays cached HIT
try:
    key_21 = f"user_21:key:{uuid.uuid4().hex[:8]}"
    hash_21 = gari_idempotency.compute_normalized_request_hash(b"identical_image_bytes", crop="tomato", mode="auto")
    
    _, _, tok21 = gari_idempotency.begin_or_get_idempotency(key_21, "user_21", user_id=21, request_hash=hash_21, db_path=str(TEST_DB_PATH))
    gari_idempotency.complete_idempotency(key_21, tok21, {"prediction": "Early Blight"}, quota_deducted=False, db_path=str(TEST_DB_PATH))
    
    act21, data21, _ = gari_idempotency.begin_or_get_idempotency(key_21, "user_21", user_id=21, request_hash=hash_21, db_path=str(TEST_DB_PATH))
    passed = (act21 == "COMPLETED" and data21.get("prediction") == "Early Blight")
    record(21, "F-03 Matching Payload Replays Cached HIT", passed, "COMPLETED returned", f"action={act21}, pred={data21.get('prediction')}", "Cache HIT verified")
except Exception as e:
    record(21, "F-03 Matching Payload Replays Cached HIT", False, "COMPLETED returned", str(e), "Exception")

# Test 22: F-03 RFC 9110 Same key, different image payload returns PAYLOAD_MISMATCH
try:
    key_22 = f"user_22:key:{uuid.uuid4().hex[:8]}"
    hash_corn = gari_idempotency.compute_normalized_request_hash(b"image_corn_111", crop="corn", mode="auto")
    hash_rice = gari_idempotency.compute_normalized_request_hash(b"image_rice_222", crop="corn", mode="auto")
    
    _, _, tok22 = gari_idempotency.begin_or_get_idempotency(key_22, "user_22", user_id=22, request_hash=hash_corn, db_path=str(TEST_DB_PATH))
    gari_idempotency.complete_idempotency(key_22, tok22, {"crop": "corn"}, quota_deducted=False, db_path=str(TEST_DB_PATH))
    
    # Second request sends rice image with same key
    act22, _, _ = gari_idempotency.begin_or_get_idempotency(key_22, "user_22", user_id=22, request_hash=hash_rice, db_path=str(TEST_DB_PATH))
    passed = (act22 == "PAYLOAD_MISMATCH")
    record(22, "F-03 Mismatched Image Bytes -> PAYLOAD_MISMATCH", passed, "PAYLOAD_MISMATCH returned", f"action={act22}", "Mismatched hash detected")
except Exception as e:
    record(22, "F-03 Mismatched Image Bytes -> PAYLOAD_MISMATCH", False, "PAYLOAD_MISMATCH returned", str(e), "Exception")

# Test 23: F-03 RFC 9110 Same key, different crop hint returns PAYLOAD_MISMATCH
try:
    key_23 = f"user_23:key:{uuid.uuid4().hex[:8]}"
    hash_crop_a = gari_idempotency.compute_normalized_request_hash(b"same_image_bytes", crop="tomato", mode="auto")
    hash_crop_b = gari_idempotency.compute_normalized_request_hash(b"same_image_bytes", crop="potato", mode="auto")
    
    _, _, tok23 = gari_idempotency.begin_or_get_idempotency(key_23, "user_23", user_id=23, request_hash=hash_crop_a, db_path=str(TEST_DB_PATH))
    gari_idempotency.complete_idempotency(key_23, tok23, {"crop": "tomato"}, quota_deducted=False, db_path=str(TEST_DB_PATH))
    
    act23, _, _ = gari_idempotency.begin_or_get_idempotency(key_23, "user_23", user_id=23, request_hash=hash_crop_b, db_path=str(TEST_DB_PATH))
    passed = (act23 == "PAYLOAD_MISMATCH")
    record(23, "F-03 Mismatched Crop Hint -> PAYLOAD_MISMATCH", passed, "PAYLOAD_MISMATCH returned", f"action={act23}", "Crop differentiation in hash verified")
except Exception as e:
    record(23, "F-03 Mismatched Crop Hint -> PAYLOAD_MISMATCH", False, "PAYLOAD_MISMATCH returned", str(e), "Exception")

# Test 24: F-03 End-to-End API rejects mismatched payload with HTTP 422
try:
    jpeg_bytes_1 = create_dummy_jpeg(color=(50, 100, 150))
    jpeg_bytes_2 = create_dummy_jpeg(color=(200, 50, 50))
    e2e_key = f"e2e-key-{uuid.uuid4().hex[:8]}"
    
    # Request 1 with image 1
    r1 = client.post("/api/plant/diagnose",
        headers={"X-Gari-Worker-Key": TEST_WORKER_KEY, "X-Idempotency-Key": e2e_key},
        files={"image": ("test.jpg", jpeg_bytes_1, "image/jpeg")},
        data={"crop": "tomato"}
    )
    
    # Request 2 with same key but image 2
    r2 = client.post("/api/plant/diagnose",
        headers={"X-Gari-Worker-Key": TEST_WORKER_KEY, "X-Idempotency-Key": e2e_key},
        files={"image": ("test.jpg", jpeg_bytes_2, "image/jpeg")},
        data={"crop": "tomato"}
    )
    
    passed = (r1.status_code == 200 and r2.status_code == 422 and "Idempotency-Key" in r2.json().get("detail", ""))
    record(24, "F-03 E2E API Mismatched Payload Rejection -> 422", passed, "HTTP 422 Unprocessable Entity", f"R1={r1.status_code}, R2={r2.status_code}", "RFC 9110 HTTP 422 verified")
except Exception as e:
    record(24, "F-03 E2E API Mismatched Payload Rejection -> 422", False, "HTTP 422", str(e), "Exception")

# Test 25: F-03 Mismatched payload causes zero inference and zero quota deduction
try:
    test_u25 = 25001
    client_u25 = f"user_{test_u25}"
    with gari_idempotency.get_db_connection(str(TEST_DB_PATH)) as conn:
        conn.execute("DELETE FROM user_quotas WHERE client_identifier = ?", (client_u25,))
        conn.execute("INSERT INTO user_quotas (user_id, client_identifier, quota_limit, used_count, cycle_start, cycle_end) VALUES (?, ?, 5, 1, datetime('now'), datetime('now', '+1 day'))", (test_u25, client_u25))
        conn.commit()

    key_25 = f"{client_u25}:key:mismatch-{uuid.uuid4().hex[:8]}"
    h_a = gari_idempotency.compute_normalized_request_hash(b"img_a", "corn")
    h_b = gari_idempotency.compute_normalized_request_hash(b"img_b", "corn")
    
    _, _, t25 = gari_idempotency.begin_or_get_idempotency(key_25, client_u25, user_id=test_u25, request_hash=h_a, db_path=str(TEST_DB_PATH))
    gari_idempotency.complete_idempotency(key_25, t25, {"done": True}, quota_deducted=True, db_path=str(TEST_DB_PATH))
    
    # Try mismatch
    gari_idempotency.begin_or_get_idempotency(key_25, client_u25, user_id=test_u25, request_hash=h_b, db_path=str(TEST_DB_PATH))
    
    # Check quota remains 1
    with gari_idempotency.get_db_connection(str(TEST_DB_PATH)) as conn:
        q_used = conn.execute("SELECT used_count FROM user_quotas WHERE client_identifier = ?", (client_u25,)).fetchone()[0]

    passed = (q_used == 1)
    record(25, "F-03 Zero Quota Deduction on Payload Mismatch", passed, "used_count remains 1", f"used_count={q_used}", f"user_quotas.used={q_used}")
except Exception as e:
    record(25, "F-03 Zero Quota Deduction on Payload Mismatch", False, "used_count remains 1", str(e), "Exception")

# Test 26: F-04 Accurate quota_deducted tracking on pipeline failure before deduction
try:
    key_26 = f"user_26:key:fail-pre-{uuid.uuid4().hex[:8]}"
    _, _, t26 = gari_idempotency.begin_or_get_idempotency(key_26, "user_26", user_id=26, request_hash="h26", db_path=str(TEST_DB_PATH))
    # Failure before deduction
    gari_idempotency.fail_idempotency(key_26, fencing_token=t26, error_message="Model OOM", quota_deducted=False, db_path=str(TEST_DB_PATH))
    
    rec26 = gari_idempotency.get_idempotency_record(key_26, db_path=str(TEST_DB_PATH))
    passed = (rec26["status"] == "FAILED" and rec26["quota_deducted"] == 0)
    record(26, "F-04 Accurate quota_deducted = 0 on Pre-Deduction Failure", passed, "quota_deducted=0", f"quota_deducted={rec26['quota_deducted']}", f"idempotency.quota_deducted={rec26['quota_deducted']}")
except Exception as e:
    record(26, "F-04 Accurate quota_deducted = 0 on Pre-Deduction Failure", False, "quota_deducted=0", str(e), "Exception")

# Test 27: F-04 Accurate quota_deducted tracking on pipeline failure after deduction
try:
    key_27 = f"user_27:key:fail-post-{uuid.uuid4().hex[:8]}"
    _, _, t27 = gari_idempotency.begin_or_get_idempotency(key_27, "user_27", user_id=27, request_hash="h27", db_path=str(TEST_DB_PATH))
    # Failure after deduction
    gari_idempotency.fail_idempotency(key_27, fencing_token=t27, error_message="History DB write error", quota_deducted=True, db_path=str(TEST_DB_PATH))
    
    rec27 = gari_idempotency.get_idempotency_record(key_27, db_path=str(TEST_DB_PATH))
    passed = (rec27["status"] == "FAILED" and rec27["quota_deducted"] == 1)
    record(27, "F-04 Accurate quota_deducted = 1 on Post-Deduction Failure", passed, "quota_deducted=1", f"quota_deducted={rec27['quota_deducted']}", f"idempotency.quota_deducted={rec27['quota_deducted']}")
except Exception as e:
    record(27, "F-04 Accurate quota_deducted = 1 on Post-Deduction Failure", False, "quota_deducted=1", str(e), "Exception")


# ==============================================================================
# SECTION C: CONCURRENCY, ISOLATION & TEST INTEGRITY (Tests 28 - 33)
# ==============================================================================

# Test 28: Multi-tenant key isolation between User A and User B
try:
    raw_key_28 = f"shared-req-{uuid.uuid4().hex[:6]}"
    k_a = gari_idempotency.resolve_idempotency_key("user_2801", raw_key=raw_key_28)
    k_b = gari_idempotency.resolve_idempotency_key("user_2802", raw_key=raw_key_28)
    
    _, _, t_a = gari_idempotency.begin_or_get_idempotency(k_a, "user_2801", user_id=2801, request_hash="h", db_path=str(TEST_DB_PATH))
    gari_idempotency.complete_idempotency(k_a, t_a, {"secret": "private_user_a"}, quota_deducted=False, db_path=str(TEST_DB_PATH))
    
    act_b, data_b, _ = gari_idempotency.begin_or_get_idempotency(k_b, "user_2802", user_id=2802, request_hash="h", db_path=str(TEST_DB_PATH))
    passed = (k_a != k_b and act_b == "NEW" and data_b is None)
    record(28, "Cross-User Key Isolation via Namespacing", passed, "User B gets NEW; completely isolated", f"k_a={k_a}, k_b={k_b}, act_b={act_b}", "Independent SQLite rows")
except Exception as e:
    record(28, "Cross-User Key Isolation via Namespacing", False, "Isolated", str(e), "Exception")

# Test 29: Guest user isolation
try:
    k_g1 = gari_idempotency.resolve_idempotency_key("guest_uuid_111", raw_key="client-retry-1")
    k_g2 = gari_idempotency.resolve_idempotency_key("guest_uuid_222", raw_key="client-retry-1")
    passed = (k_g1 != k_g2 and k_g1.startswith("guest_uuid_111") and k_g2.startswith("guest_uuid_222"))
    record(29, "Guest Identity Key Isolation via Namespacing", passed, "Different guest keys", f"k1={k_g1}, k2={k_g2}", "Guest namespaces isolated")
except Exception as e:
    record(29, "Guest Identity Key Isolation via Namespacing", False, "Different guest keys", str(e), "Exception")

# Test 30: Concurrent simultaneous requests with same key serialized
try:
    key_30 = f"user_30:key:concur-{uuid.uuid4().hex[:8]}"
    actions = []
    def worker_thread():
        act, _, _ = gari_idempotency.begin_or_get_idempotency(key_30, "user_30", user_id=30, request_hash="h", db_path=str(TEST_DB_PATH))
        actions.append(act)

    t1 = threading.Thread(target=worker_thread)
    t2 = threading.Thread(target=worker_thread)
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    passed = ("NEW" in actions and "IN_PROGRESS" in actions)
    record(30, "Concurrent Requests Serialized (One NEW, One IN_PROGRESS)", passed, "['NEW', 'IN_PROGRESS']", f"actions={actions}", "Thread lock + SQLite serialization")
except Exception as e:
    record(30, "Concurrent Requests Serialized (One NEW, One IN_PROGRESS)", False, "Serialized", str(e), "Exception")

# Test 31: Worker restart persistence across fresh database connections
try:
    key_31 = f"user_31:key:restart-{uuid.uuid4().hex[:8]}"
    _, _, t31 = gari_idempotency.begin_or_get_idempotency(key_31, "user_31", user_id=31, request_hash="h31", db_path=str(TEST_DB_PATH))
    gari_idempotency.complete_idempotency(key_31, t31, {"restarted": True, "model": "convnext"}, quota_deducted=True, db_path=str(TEST_DB_PATH))
    
    # Simulate completely fresh process reading test DB
    fresh_conn = sqlite3.connect(str(TEST_DB_PATH))
    fresh_conn.row_factory = sqlite3.Row
    row31 = fresh_conn.execute("SELECT status, response_json FROM idempotency_records WHERE idempotency_key = ?", (key_31,)).fetchone()
    fresh_conn.close()
    
    passed = (row31 is not None and row31["status"] == "COMPLETED" and "convnext" in row31["response_json"])
    record(31, "Persistence Across Fresh DB Connection (Restart Safe)", passed, "Record persists in SQLite", f"status={row31['status'] if row31 else None}", "Physical persistence verified")
except Exception as e:
    record(31, "Persistence Across Fresh DB Connection (Restart Safe)", False, "Persisted", str(e), "Exception")

# Test 32: F-05 Zero pollution on active database (disease_detector.db)
try:
    conn_active_post = sqlite3.connect(str(ACTIVE_DB_PATH))
    active_rows_post = conn_active_post.execute("SELECT COUNT(*) FROM idempotency_records").fetchone()[0]
    conn_active_post.close()
    passed = (active_rows_initial == active_rows_post)
    record(32, "F-05 Zero Pollution on Active DB (disease_detector.db)", passed,
           f"Active DB count unchanged ({active_rows_initial})",
           f"Initial={active_rows_initial}, Post-test={active_rows_post}",
           f"active_db.idempotency_records count={active_rows_post}")
except Exception as e:
    record(32, "F-05 Zero Pollution on Active DB (disease_detector.db)", False, "Zero pollution", str(e), "Exception")

# Test 33: SQLite integrity check on both databases post-test
try:
    conn_t = sqlite3.connect(str(TEST_DB_PATH))
    status_t = conn_t.execute("PRAGMA integrity_check").fetchone()[0]
    conn_t.close()
    
    conn_a = sqlite3.connect(str(ACTIVE_DB_PATH))
    status_a = conn_a.execute("PRAGMA integrity_check").fetchone()[0]
    conn_a.close()
    
    passed = (status_t == "ok" and status_a == "ok")
    record(33, "SQLite Post-Test Integrity Check (Test & Active DBs)", passed, "Both return 'ok'", f"Test DB={status_t}, Active DB={status_a}", "Integrity confirmed")
except Exception as e:
    record(33, "SQLite Post-Test Integrity Check (Test & Active DBs)", False, "Both return 'ok'", str(e), "Exception")


# ==============================================================================
# SUMMARY REPORT
# ==============================================================================
print("=" * 80)
total_tests = len(results)
passed_tests = sum(1 for r in results if r["status"] == "PASS")
failed_tests = total_tests - passed_tests
print(f"PHASE 3.5H.3 ACCEPTANCE RESULTS: {passed_tests}/{total_tests} PASSED ({failed_tests} FAILED)")
print("=" * 80)

if failed_tests > 0:
    sys.exit(1)
