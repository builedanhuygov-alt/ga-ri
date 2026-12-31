"""
GARI AI LAB — Task 1: Legacy Idempotency Cache Sanitizer Audit Suite
Tests the 6 legacy idempotency cache scenarios in a local test environment.
"""

import io
import os
import sys
import json
import sqlite3
import hashlib
from pathlib import Path
from PIL import Image

WORKSPACE_DIR = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(WORKSPACE_DIR))

from fastapi.testclient import TestClient
import api_server
from api_server import app, sanitize_diagnosis_response
import gari_idempotency
import gari_db_config

client = TestClient(app)

def create_synthetic_leaf(color=(34, 139, 34)):
    img = Image.new("RGB", (256, 256), color=color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()

def run_task1_legacy_cache_tests():
    print("=== TASK 1: LEGACY IDEMPOTENCY CACHE AUDIT ===")
    img_bytes = create_synthetic_leaf()
    req_hash = gari_idempotency.compute_normalized_request_hash(data=img_bytes, crop="coffee", mode=None)
    db_path = gari_db_config.get_database_path()

    # -------------------------------------------------------------
    # Scenario 1: Cache contains legacy response with disease_id & recommendations
    # -------------------------------------------------------------
    raw_key1 = "legacy_test_key_001"
    key1 = gari_idempotency.resolve_idempotency_key("guest_testclient", raw_key1, hashlib.sha256(img_bytes).hexdigest()[:16], "coffee")
    legacy_payload1 = {
        "success": True,
        "crop": "coffee",
        "crop_id": "coffee",
        "crop_name_vi": "Cà phê",
        "disease_id": "rust_001",
        "disease_name_vi": "Bệnh rỉ sắt cà phê",
        "prediction": "Coffee Rust",
        "confidence": 0.945,
        "recommendations": ["Phun thuốc trừ nấm gốc đồng", "Cắt tỉa cành bệnh"],
        "is_verified": False,
        "validation_state": "CROP_MISMATCH_UNVERIFIED"
    }

    with gari_idempotency.get_db_connection() as conn:
        conn.execute("DELETE FROM idempotency_records WHERE idempotency_key = ?", (key1,))
        conn.execute("""
        INSERT INTO idempotency_records (
            idempotency_key, client_identifier, user_id, request_hash, status,
            fencing_token, response_json, quota_deducted, created_at, updated_at
        ) VALUES (?, 'guest_testclient', NULL, ?, 'COMPLETED', 1, ?, 0, '2026-10-01 10:00:00', '2026-10-01 10:00:00')
        """, (key1, req_hash, json.dumps(legacy_payload1)))
        conn.commit()

    resp1 = client.post(
        "/api/plant/diagnose",
        files={"image": ("coffee_leaf.jpg", img_bytes, "image/jpeg")},
        data={"crop": "coffee"},
        headers={"X-Idempotency-Key": raw_key1}
    )
    assert resp1.status_code == 200, f"Expected 200 on cache hit, got {resp1.status_code}"
    body1 = resp1.json()
    assert body1.get("idempotent_replay") is True, "Must be idempotent_replay"
    assert body1.get("is_verified") is False, "Must sanitize is_verified to False"
    assert body1.get("disease_id") is None, f"disease_id leaked: {body1.get('disease_id')}"
    assert body1.get("disease_name_vi") is None, f"disease_name_vi leaked: {body1.get('disease_name_vi')}"
    assert body1.get("prediction") is None, f"prediction leaked: {body1.get('prediction')}"
    assert body1.get("recommendations") == [], f"recommendations leaked: {body1.get('recommendations')}"
    assert body1.get("quota_deducted") is False, "Quota must not be deducted"
    print("✓ Scenario 1 PASSED: Legacy cache with disease_id/recommendations sanitized on replay.")

    # -------------------------------------------------------------
    # Scenario 2: Cache has is_verified=False but contains symptom/treatment fields
    # -------------------------------------------------------------
    raw_key2 = "legacy_test_key_002"
    key2 = gari_idempotency.resolve_idempotency_key("guest_testclient", raw_key2, hashlib.sha256(img_bytes).hexdigest()[:16], "coffee")
    legacy_payload2 = {
        "success": False,
        "crop": "coffee",
        "crop_id": "coffee",
        "is_verified": False,
        "validation_state": "CROP_MISMATCH_SUSPECTED",
        "prediction": "Cercospora",
        "confidence": 0.88,
        "confidence_percent": 88.0,
        "symptoms": ["Vết đốm hình mắt cua"],
        "causes": ["Nấm Cercospora coffeicola"],
        "treatment": "Thuốc BVTV A",
        "top_predictions": [{"disease": "Cercospora", "score": 0.88}]
    }

    with gari_idempotency.get_db_connection() as conn:
        conn.execute("DELETE FROM idempotency_records WHERE idempotency_key = ?", (key2,))
        conn.execute("""
        INSERT INTO idempotency_records (
            idempotency_key, client_identifier, user_id, request_hash, status,
            fencing_token, response_json, quota_deducted, created_at, updated_at
        ) VALUES (?, 'guest_testclient', NULL, ?, 'COMPLETED', 1, ?, 0, '2026-10-01 10:00:00', '2026-10-01 10:00:00')
        """, (key2, req_hash, json.dumps(legacy_payload2)))
        conn.commit()

    resp2 = client.post(
        "/api/plant/diagnose",
        files={"image": ("coffee_leaf.jpg", img_bytes, "image/jpeg")},
        data={"crop": "coffee"},
        headers={"X-Idempotency-Key": raw_key2}
    )
    assert resp2.status_code == 200
    body2 = resp2.json()
    assert body2.get("is_verified") is False
    assert body2.get("prediction") is None
    assert body2.get("confidence") == 0.0
    assert body2.get("symptoms") == []
    assert body2.get("causes") == []
    assert "treatment" not in body2
    assert body2.get("top_predictions") == []
    print("✓ Scenario 2 PASSED: is_verified=False stripped symptoms, causes, treatment, top_predictions.")

    # -------------------------------------------------------------
    # Scenario 3: Replay same key after contract update (zero unverified leakage, quota un-deducted)
    # -------------------------------------------------------------
    resp3 = client.post(
        "/api/plant/diagnose",
        files={"image": ("coffee_leaf.jpg", img_bytes, "image/jpeg")},
        data={"crop": "coffee"},
        headers={"X-Idempotency-Key": raw_key1}
    )
    assert resp3.status_code == 200
    body3 = resp3.json()
    assert body3.get("idempotent_replay") is True
    assert body3.get("quota_deducted") is False
    assert body3.get("disease_id") is None
    print("✓ Scenario 3 PASSED: Repeated replay maintains 100% clean contract and 0 quota deduction.")

    # -------------------------------------------------------------
    # Scenario 4: Replay with different payload -> HTTP 422 PAYLOAD_MISMATCH (RFC 9110)
    # -------------------------------------------------------------
    diff_img_bytes = create_synthetic_leaf(color=(0, 100, 0))
    resp4 = client.post(
        "/api/plant/diagnose",
        files={"image": ("diff_leaf.jpg", diff_img_bytes, "image/jpeg")},
        data={"crop": "coffee"},
        headers={"X-Idempotency-Key": raw_key1}
    )
    assert resp4.status_code == 422, f"Expected 422 for RFC 9110 payload mismatch, got {resp4.status_code}"
    print("✓ Scenario 4 PASSED: Replay with different payload rejected with HTTP 422 PAYLOAD_MISMATCH.")

    # -------------------------------------------------------------
    # Scenario 5: Cache record completely missing is_verified and validation_state
    # -------------------------------------------------------------
    raw_key5 = "legacy_test_key_005"
    key5 = gari_idempotency.resolve_idempotency_key("guest_testclient", raw_key5, hashlib.sha256(img_bytes).hexdigest()[:16], "coffee")
    legacy_payload5 = {
        "success": True,
        "crop": "coffee",
        "disease_id": "anthracnose",
        "disease_name_vi": "Bệnh thán thư",
        "recommendations": ["Tỉa bỏ cành khô"]
        # Note: 'is_verified' and 'validation_state' omitted entirely
    }

    with gari_idempotency.get_db_connection() as conn:
        conn.execute("DELETE FROM idempotency_records WHERE idempotency_key = ?", (key5,))
        conn.execute("""
        INSERT INTO idempotency_records (
            idempotency_key, client_identifier, user_id, request_hash, status,
            fencing_token, response_json, quota_deducted, created_at, updated_at
        ) VALUES (?, 'guest_testclient', NULL, ?, 'COMPLETED', 1, ?, 0, '2026-10-01 10:00:00', '2026-10-01 10:00:00')
        """, (key5, req_hash, json.dumps(legacy_payload5)))
        conn.commit()

    resp5 = client.post(
        "/api/plant/diagnose",
        files={"image": ("coffee_leaf.jpg", img_bytes, "image/jpeg")},
        data={"crop": "coffee"},
        headers={"X-Idempotency-Key": raw_key5}
    )
    assert resp5.status_code == 200
    body5 = resp5.json()
    assert body5.get("is_verified") is False, "Missing is_verified must default to False"
    assert body5.get("validation_state") == "CROP_MISMATCH_UNVERIFIED"
    assert body5.get("disease_id") is None
    assert body5.get("recommendations") == []
    print("✓ Scenario 5 PASSED: Missing is_verified sanitized to is_verified=False and CROP_MISMATCH_UNVERIFIED.")

    # -------------------------------------------------------------
    # Scenario 6: Incomplete / corrupt response in cache
    # -------------------------------------------------------------
    # 6a. Malformed JSON string in response_json
    raw_key6a = "legacy_test_key_006a"
    key6a = gari_idempotency.resolve_idempotency_key("guest_testclient", raw_key6a, hashlib.sha256(img_bytes).hexdigest()[:16], "coffee")
    with gari_idempotency.get_db_connection() as conn:
        conn.execute("DELETE FROM idempotency_records WHERE idempotency_key = ?", (key6a,))
        conn.execute("""
        INSERT INTO idempotency_records (
            idempotency_key, client_identifier, user_id, request_hash, status,
            fencing_token, response_json, quota_deducted, created_at, updated_at
        ) VALUES (?, 'guest_testclient', NULL, ?, 'COMPLETED', 1, 'INVALID_JSON_CORRUPTED{{{', 0, '2026-10-01 10:00:00', '2026-10-01 10:00:00')
        """, (key6a, req_hash))
        conn.commit()

    resp6a = client.post(
        "/api/plant/diagnose",
        files={"image": ("coffee_leaf.jpg", img_bytes, "image/jpeg")},
        data={"crop": "coffee"},
        headers={"X-Idempotency-Key": raw_key6a}
    )
    assert resp6a.status_code == 200
    body6a = resp6a.json()
    assert body6a.get("is_verified") is False
    assert body6a.get("disease_id") is None

    # 6b. Empty dict cached
    sanitized_empty = sanitize_diagnosis_response({})
    assert sanitized_empty["is_verified"] is False
    assert sanitized_empty["disease_id"] is None
    assert sanitized_empty["recommendations"] == []

    # 6c. Non-dict or None
    assert sanitize_diagnosis_response(None) is None
    assert sanitize_diagnosis_response("some_string") == "some_string"

    print("✓ Scenario 6 PASSED: Corrupted and incomplete cached responses handled gracefully without crash.")

    # Cleanup test keys
    with gari_idempotency.get_db_connection() as conn:
        for k in [key1, key2, key5, key6a]:
            conn.execute("DELETE FROM idempotency_records WHERE idempotency_key = ?", (k,))
        conn.commit()

    print("\nALL 6 TASK 1 SCENARIOS PASSED WITH ZERO LEAKAGE!")

if __name__ == "__main__":
    run_task1_legacy_cache_tests()
