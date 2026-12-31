"""
GARI AgriTech AI Lab — Phase 3.5H.7: SQLite Database Isolation Test Suite
File: tests/test_phase_3_5h_7_isolation.py
Purpose: Strictly validates physical and logical SQLite database isolation between
Production, Preview, Test, and Development environments.
"""
import os
import sys
import sqlite3
import hashlib
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

PROD_DB_HASH = "2c9506a48357620dc24a2c3465e422b4b6dffbbe7e8aa4a961f1221f0e6a7811"

def reset_env(old_env):
    os.environ.clear()
    os.environ.update(old_env)
    import gari_db_config
    gari_db_config.set_custom_database_path(None)


def get_file_sha256(path: Path) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def test_01_preview_environment_resolves_preview_db():
    """Scenario 1: APP_ENV=preview resolves to disease_detector_preview.db."""
    os.environ["APP_ENV"] = "preview"
    import gari_db_config
    assert gari_db_config.get_runtime_environment() == "preview"
    resolved = gari_db_config.get_database_path()
    assert resolved == gari_db_config.PREVIEW_DB_PATH
    assert resolved.name == "disease_detector_preview.db"
    print("PASS: Scenario 1 — Preview environment resolves preview DB")


def test_02_production_environment_resolves_prod_db():
    """Scenario 2: APP_ENV=production resolves to disease_detector.db."""
    os.environ["APP_ENV"] = "production"
    import gari_db_config
    assert gari_db_config.get_runtime_environment() == "production"
    resolved = gari_db_config.get_database_path()
    assert resolved == gari_db_config.PROD_DB_PATH
    assert resolved.name == "disease_detector.db"
    print("PASS: Scenario 2 — Production environment resolves prod DB")


def test_03_test_environment_resolves_test_db():
    """Scenario 3: APP_ENV=test resolves to disease_detector_test.db."""
    os.environ["APP_ENV"] = "test"
    import gari_db_config
    assert gari_db_config.get_runtime_environment() == "test"
    resolved = gari_db_config.get_database_path()
    assert resolved == gari_db_config.TEST_DB_PATH
    assert resolved.name == "disease_detector_test.db"
    print("PASS: Scenario 3 — Test environment resolves test DB")


def test_04_preview_fail_closed_guard_against_prod_db():
    """Scenario 4: Preview environment raises RuntimeError if explicitly pointed to prod DB."""
    os.environ["APP_ENV"] = "preview"
    import gari_db_config
    
    # 4a: via programmatic override
    threw_prog = False
    try:
        gari_db_config.set_custom_database_path(gari_db_config.PROD_DB_PATH)
    except RuntimeError as exc:
        threw_prog = True
        assert "[GARI_DATA_ISOLATION_VIOLATION]" in str(exc)
    assert threw_prog, "Expected RuntimeError when setting programmatic Prod DB path in preview!"

    # 4b: via DATABASE_PATH env var
    os.environ["DATABASE_PATH"] = str(gari_db_config.PROD_DB_PATH)
    threw_env = False
    try:
        gari_db_config.get_database_path()
    except RuntimeError as exc:
        threw_env = True
        assert "[GARI_DATA_ISOLATION_VIOLATION]" in str(exc)
    assert threw_env, "Expected RuntimeError when pointing DATABASE_PATH to Prod DB in preview!"
    print("PASS: Scenario 4 — Preview fail-closed guard against prod DB")


def test_05_test_fail_closed_guard_against_prod_db():
    """Scenario 5: Test environment raises RuntimeError if explicitly pointed to prod DB."""
    os.environ["APP_ENV"] = "test"
    import gari_db_config
    
    threw = False
    try:
        gari_db_config.set_custom_database_path(gari_db_config.PROD_DB_PATH)
    except RuntimeError as exc:
        threw = True
        assert "[GARI_DATA_ISOLATION_VIOLATION]" in str(exc)
    assert threw, "Expected RuntimeError when setting programmatic Prod DB path in test!"
    print("PASS: Scenario 5 — Test fail-closed guard against prod DB")


def test_06_database_path_env_var_override_in_preview():
    """Scenario 6: Preview respects explicit custom DATABASE_PATH as long as it's isolated."""
    os.environ["APP_ENV"] = "preview"
    custom_preview = ROOT_DIR / "database" / "disease_detector_preview_custom.db"
    os.environ["DATABASE_PATH"] = str(custom_preview)
    
    import gari_db_config
    assert gari_db_config.get_database_path() == custom_preview.resolve()
    print("PASS: Scenario 6 — Explicit DATABASE_PATH override in preview")


def test_07_programmatic_set_custom_database_path():
    """Scenario 7: set_custom_database_path() programmatic override takes top precedence."""
    os.environ["APP_ENV"] = "test"
    custom_test = ROOT_DIR / "database" / "disease_detector_custom_test.db"
    
    import gari_db_config
    gari_db_config.set_custom_database_path(custom_test)
    assert gari_db_config.get_database_path() == custom_test.resolve()
    print("PASS: Scenario 7 — Programmatic set_custom_database_path override")


def test_08_writes_to_preview_db_do_not_mutate_prod_db():
    """Scenario 8: Preview DB writes must leave Production DB bit-for-bit identical."""
    os.environ["APP_ENV"] = "preview"
    import gari_db_config
    
    # Check Prod hash before write
    hash_before = get_file_sha256(gari_db_config.PROD_DB_PATH)
    assert hash_before == PROD_DB_HASH, "Production DB hash mismatch before test!"
    
    # Write to preview database
    with gari_db_config.get_connection() as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS _test_isolation_marker (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            marker TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        """)
        conn.execute("INSERT INTO _test_isolation_marker (marker) VALUES ('preview_isolation_write_test');")
        conn.commit()
        
    # Verify marker is in preview db
    with gari_db_config.get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT count(*) FROM _test_isolation_marker WHERE marker = 'preview_isolation_write_test';")
        assert cur.fetchone()[0] >= 1
        
    # Verify marker does NOT exist in production db
    with sqlite3.connect(str(gari_db_config.PROD_DB_PATH)) as pconn:
        pcur = pconn.cursor()
        pcur.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name='_test_isolation_marker';")
        assert pcur.fetchone()[0] == 0, "ISOLATION FAILURE: marker table leaked into Production DB!"
        
    # Check Prod hash after write
    hash_after = get_file_sha256(gari_db_config.PROD_DB_PATH)
    assert hash_after == PROD_DB_HASH, f"ISOLATION FAILURE: Production DB hash mutated! {hash_after}"
    print("PASS: Scenario 8 — Writes to Preview DB do not mutate Prod DB (SHA-256 untouched)")


def test_09_quota_operations_in_preview_are_fully_isolated():
    """Scenario 9: Quota checks and updates in Preview do not affect Production quotas."""
    os.environ["APP_ENV"] = "preview"
    import gari_quota
    import gari_db_config
    
    preview_user_key = "usr_preview_isolation_test_9999"
    
    # Reset preview user quota in preview DB
    with gari_db_config.get_connection() as conn:
        conn.execute("DELETE FROM user_quotas WHERE client_identifier = ?", (preview_user_key,))
        conn.commit()
        
    # Get or create record in preview
    quota_res = gari_quota.get_or_create_quota_record(client_id=preview_user_key, user_id=9999)
    assert quota_res is not None
    assert quota_res["used_count"] == 0
    
    # Deduct quota in preview
    deduct_res = gari_quota.deduct_quota_atomic(client_id=preview_user_key, user_id=9999)
    assert deduct_res["can_classify"] is True
    assert deduct_res["used_count"] == 1
    
    # Verify it exists in preview db
    with gari_db_config.get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT used_count FROM user_quotas WHERE client_identifier = ?", (preview_user_key,))
        row = cur.fetchone()
        assert row is not None and row[0] == 1
        
    # Verify it does NOT exist in production db
    with sqlite3.connect(str(gari_db_config.PROD_DB_PATH)) as pconn:
        pcur = pconn.cursor()
        pcur.execute("SELECT count(*) FROM user_quotas WHERE client_identifier = ?", (preview_user_key,))
        assert pcur.fetchone()[0] == 0, "ISOLATION FAILURE: preview quota leaked into Production DB!"
        
    # Verify Prod DB hash is intact
    assert get_file_sha256(gari_db_config.PROD_DB_PATH) == PROD_DB_HASH
    print("PASS: Scenario 9 — Quota operations in Preview are completely isolated from Prod")


def test_10_idempotency_claims_in_preview_are_fully_isolated():
    """Scenario 10: Idempotency claims in Preview do not affect Production idempotency records."""
    os.environ["APP_ENV"] = "preview"
    import gari_idempotency
    import gari_db_config
    
    preview_idem_key = "idem_preview_isolation_test_key_001"
    client_id = "usr_preview_test_user_001"
    payload_hash = "a" * 64
    
    # Clean up test key in preview db if exists
    with gari_db_config.get_connection() as conn:
        conn.execute("DELETE FROM idempotency_records WHERE idempotency_key = ?", (preview_idem_key,))
        conn.commit()
        
    # Begin idempotency in preview
    claim_action, record, fencing_token = gari_idempotency.begin_or_get_idempotency(
        idempotency_key=preview_idem_key,
        client_identifier=client_id,
        user_id=1,
        request_hash=payload_hash
    )
    assert claim_action == "NEW"
    assert fencing_token == 1
    
    # Complete idempotency in preview
    comp_ok = gari_idempotency.complete_idempotency(
        idempotency_key=preview_idem_key,
        fencing_token=fencing_token,
        response_data={"diagnosis": "healthy", "status": "success"},
        quota_deducted=True
    )
    assert comp_ok is True
    
    # Verify in preview db
    with gari_db_config.get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT status FROM idempotency_records WHERE idempotency_key = ?", (preview_idem_key,))
        row = cur.fetchone()
        assert row is not None and row[0] == "COMPLETED"
        
    # Verify Production DB has exactly 29 rows and does NOT have the preview key
    with sqlite3.connect(str(gari_db_config.PROD_DB_PATH)) as pconn:
        pcur = pconn.cursor()
        pcur.execute("SELECT count(*) FROM idempotency_records;")
        prod_count = pcur.fetchone()[0]
        assert prod_count == 29, f"Expected 29 rows in prod idempotency_records, found {prod_count}!"
        
        pcur.execute("SELECT count(*) FROM idempotency_records WHERE idempotency_key = ?", (preview_idem_key,))
        assert pcur.fetchone()[0] == 0, "ISOLATION FAILURE: preview idempotency record leaked into Production DB!"
        
    # Verify Prod DB hash is intact
    assert get_file_sha256(gari_db_config.PROD_DB_PATH) == PROD_DB_HASH
    print("PASS: Scenario 10 — Idempotency claims in Preview are completely isolated from Prod (29 prod rows unchanged)")


def run_all_tests():
    tests = [
        test_01_preview_environment_resolves_preview_db,
        test_02_production_environment_resolves_prod_db,
        test_03_test_environment_resolves_test_db,
        test_04_preview_fail_closed_guard_against_prod_db,
        test_05_test_fail_closed_guard_against_prod_db,
        test_06_database_path_env_var_override_in_preview,
        test_07_programmatic_set_custom_database_path,
        test_08_writes_to_preview_db_do_not_mutate_prod_db,
        test_09_quota_operations_in_preview_are_fully_isolated,
        test_10_idempotency_claims_in_preview_are_fully_isolated,
    ]
    
    passed = 0
    failed = 0
    initial_env = os.environ.copy()
    
    print("\n" + "="*70)
    print("GARI PHASE 3.5H.7 — SQLITE DATABASE ISOLATION TEST SUITE (10 TESTS)")
    print("="*70 + "\n")
    
    for t in tests:
        try:
            t()
            passed += 1
        except Exception as exc:
            print(f"FAIL: {t.__name__} -> {exc}")
            import traceback
            traceback.print_exc()
            failed += 1
        finally:
            reset_env(initial_env)
            
    print("\n" + "="*70)
    print(f"RESULTS: {passed}/{len(tests)} PASSED | {failed} FAILED")
    print("="*70 + "\n")
    
    if failed > 0:
        sys.exit(1)

if __name__ == "__main__":
    run_all_tests()
