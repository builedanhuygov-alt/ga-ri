import os
import sys
import sqlite3
import time
from pathlib import Path

WORKSPACE_DIR = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(WORKSPACE_DIR))

import gari_idempotency
import gari_quota

def run_quota_concurrency_audit():
    print("=" * 70)
    print("GARI QUOTA INTEGRITY & CONCURRENCY AUDIT SUITE (ISOLATED SQLITE)")
    print("=" * 70)

    # Use a unique local sqlite test file
    test_db_path = WORKSPACE_DIR / "database" / "_test_audit_concurrency.db"
    if test_db_path.exists():
        test_db_path.unlink()

    # Initialize idempotency table
    gari_idempotency.init_idempotency_database(str(test_db_path))

    # Initialize user_quotas & plant_diagnoses tables
    with sqlite3.connect(str(test_db_path)) as conn:
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("""
        CREATE TABLE IF NOT EXISTS user_quotas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_identifier TEXT UNIQUE NOT NULL,
            user_id INTEGER,
            used_count INTEGER NOT NULL DEFAULT 0,
            quota_limit INTEGER NOT NULL DEFAULT 5,
            cycle_start TEXT,
            cycle_end TEXT,
            is_vip INTEGER NOT NULL DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            last_used_at TEXT
        );
        """)
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS plant_diagnoses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            client_identifier TEXT NOT NULL,
            crop_id TEXT NOT NULL,
            disease_id TEXT NOT NULL,
            confidence REAL NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS diagnoses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER DEFAULT 1,
            farm_id INTEGER,
            plot_id INTEGER,
            farm_plot_id INTEGER,
            organization_id INTEGER,
            farm_name TEXT,
            crop_id TEXT NOT NULL,
            crop_name TEXT NOT NULL,
            image_path TEXT,
            image_preview TEXT,
            predicted_disease TEXT NOT NULL,
            disease_name_vi TEXT,
            confidence REAL NOT NULL,
            confidence_percent REAL,
            severity TEXT DEFAULT 'MEDIUM',
            top_predictions_json TEXT,
            model_name TEXT,
            model_arch TEXT,
            model_version TEXT DEFAULT '2026.1',
            diagnosis_status TEXT DEFAULT 'diagnosed',
            monitoring_status TEXT DEFAULT 'open',
            monitoring_notes TEXT,
            consent_store_image BOOLEAN DEFAULT 0,
            inference_time_ms REAL,
            device TEXT,
            user_notes TEXT,
            treatment_status TEXT DEFAULT 'pending',
            is_verified_by_expert BOOLEAN DEFAULT 0,
            attention_path TEXT,
            overlay_path TEXT,
            regions_json TEXT,
            growth_stage TEXT,
            user_symptoms TEXT,
            field_conditions TEXT,
            image_references_json TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        """)
        conn.commit()

    test_client = "audit_user_client_888"
    req_hash_1 = "hash_sample_image_coffee_v1"
    req_hash_2 = "hash_sample_image_tomato_v2"
    idem_key_1 = "idem_key_coffee_888"

    # Initialize quota record
    with sqlite3.connect(str(test_db_path)) as conn:
        conn.execute("INSERT INTO user_quotas (client_identifier, used_count, quota_limit) VALUES (?, 0, 5)", (test_client,))
        conn.commit()

    # TEST 1: First request claims PROCESSING with fencing token 1
    action, cached, token = gari_idempotency.begin_or_get_idempotency(
        idempotency_key=idem_key_1,
        client_identifier=test_client,
        request_hash=req_hash_1,
        db_path=str(test_db_path)
    )
    assert action == "NEW", f"Expected NEW, got {action}"
    assert token == 1, f"Expected token 1, got {token}"
    print("[PASS] Test 1: First request atomically claims PROCESSING (token=1, action=NEW)")

    # TEST 2: Concurrent request with same key while IN_PROGRESS is rejected
    action2, cached2, token2 = gari_idempotency.begin_or_get_idempotency(
        idempotency_key=idem_key_1,
        client_identifier=test_client,
        request_hash=req_hash_1,
        db_path=str(test_db_path)
    )
    assert action2 == "IN_PROGRESS", f"Expected IN_PROGRESS, got {action2}"
    print("[PASS] Test 2: Concurrent in-flight request intercepted (action=IN_PROGRESS)")

    # TEST 3: Mismatched payload rejection (RFC 9110)
    action_mismatch, _, _ = gari_idempotency.begin_or_get_idempotency(
        idempotency_key=idem_key_1,
        client_identifier=test_client,
        request_hash=req_hash_2, # different payload hash!
        db_path=str(test_db_path)
    )
    assert action_mismatch == "PAYLOAD_MISMATCH", f"Expected PAYLOAD_MISMATCH, got {action_mismatch}"
    print("[PASS] Test 3: Reused key with different payload rejected (RFC 9110 PAYLOAD_MISMATCH)")

    # TEST 4: Atomic Deduction & Completion in Single Transaction
    response_payload = {"success": True, "disease": "Rust", "confidence": 0.95}
    diagnosis_data = {"crop_id": "coffee", "disease_id": "Rust", "confidence": 0.95, "status": "OK"}
    success_deduct, q_info = gari_idempotency.atomic_deduct_and_complete(
        idempotency_key=idem_key_1,
        fencing_token=token,
        client_identifier=test_client,
        user_id=None,
        is_vip=False,
        response_data=response_payload,
        diagnosis_data=diagnosis_data,
        deduct_quota=True,
        db_path=str(test_db_path)
    )
    assert success_deduct is True
    assert q_info["used_count"] == 1
    assert q_info["remaining"] == 4
    print("[PASS] Test 4: Single-transaction atomic quota deduction + completion (used=1, remaining=4)")

    # TEST 5: Subsequent replay of completed request returns COMPLETED with cached response (No extra deduction)
    action_replay, cached_replay, token_replay = gari_idempotency.begin_or_get_idempotency(
        idempotency_key=idem_key_1,
        client_identifier=test_client,
        request_hash=req_hash_1,
        db_path=str(test_db_path)
    )
    assert action_replay == "COMPLETED"
    assert cached_replay["disease"] == "Rust"
    # Verify database quota was NOT incremented again!
    with sqlite3.connect(str(test_db_path)) as conn:
        row = conn.execute("SELECT used_count FROM user_quotas WHERE client_identifier = ?", (test_client,)).fetchone()
        assert row[0] == 1, f"Expected used_count 1, got {row[0]}"
    print("[PASS] Test 5: Replay of completed request returns cache without extra quota deduction")

    # TEST 6: Simulated inference failure / timeout -> marked FAILED with quota_deducted=False
    fail_key = "idem_key_fail_test"
    _, _, fail_tok = gari_idempotency.begin_or_get_idempotency(
        idempotency_key=fail_key,
        client_identifier=test_client,
        request_hash="hash_fail_req",
        db_path=str(test_db_path)
    )
    gari_idempotency.fail_idempotency(
        idempotency_key=fail_key,
        fencing_token=fail_tok,
        error_message="HTTP 504: Gateway Timeout",
        quota_deducted=False,
        db_path=str(test_db_path)
    )
    with sqlite3.connect(str(test_db_path)) as conn:
        f_row = conn.execute("SELECT status, quota_deducted FROM idempotency_records WHERE idempotency_key = ?", (fail_key,)).fetchone()
        assert f_row[0] == "FAILED"
        assert f_row[1] == 0 # quota_deducted == 0!
        # Quota used_count must still be 1!
        q_row = conn.execute("SELECT used_count FROM user_quotas WHERE client_identifier = ?", (test_client,)).fetchone()
        assert q_row[0] == 1
    print("[PASS] Test 6: Mid-inference failure / timeout safely recorded as FAILED with zero quota lost")

    # TEST 7: Simulated database rollback on error
    rollback_key = "idem_key_rollback_test"
    _, _, rb_tok = gari_idempotency.begin_or_get_idempotency(
        idempotency_key=rollback_key,
        client_identifier=test_client,
        request_hash="hash_rb_req",
        db_path=str(test_db_path)
    )
    # Attempting atomic deduction with invalid fencing token (superseded worker)
    try:
        gari_idempotency.atomic_deduct_and_complete(
            idempotency_key=rollback_key,
            fencing_token=999, # Mismatched token!
            client_identifier=test_client,
            user_id=None,
            is_vip=False,
            response_data={"res": "bad"},
            deduct_quota=True,
            db_path=str(test_db_path)
        )
        assert False, "Should have raised StaleOwnershipError"
    except gari_idempotency.StaleOwnershipError:
        print("[PASS] Test 7: Stale ownership / fencing mismatch aborted transaction atomically")

    # Cleanup test db
    try:
        test_db_path.unlink(missing_ok=True)
    except Exception:
        pass
    print("=" * 70)
    print("ALL 7 CONCURRENCY & QUOTA INTEGRITY TESTS PASSED")
    print("=" * 70)

if __name__ == "__main__":
    run_quota_concurrency_audit()
