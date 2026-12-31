"""
GARI AgriTech AI Lab — Phase 3.5H.8.3: B2B Seed Environment Guard Test Suite
File: tests/test_phase_3_5h_8_3_b2b_guard.py
Purpose: Strictly validates that B2B demo data seeding in init_b2b_database()
is fail-closed, environment-gated, and completely prevented in Production,
Unknown, and Missing environment scenarios, even when the database is empty (0 organizations).
"""
import os
import sys
import tempfile
import sqlite3
import hashlib
import gc
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

import gari_db_config
import gari_b2b

PROD_DB_PATH = gari_db_config.PROD_DB_PATH
PROD_DB_HASH = "2c9506a48357620dc24a2c3465e422b4b6dffbbe7e8aa4a961f1221f0e6a7811"

def create_isolated_test_db() -> Path:
    """Create a temporary empty SQLite database file with users table schema."""
    fd, path_str = tempfile.mkstemp(prefix="gari_test_b2b_guard_", suffix=".db")
    os.close(fd)
    db_path = Path(path_str)
    
    # Initialize basic users table so foreign keys can function
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT,
            name TEXT,
            email TEXT UNIQUE,
            account_type TEXT DEFAULT 'free',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        """)
        conn.commit()
    return db_path

def safe_cleanup(db_path: Path):
    """Safely unlink temporary SQLite database on Windows."""
    gc.collect()
    try:
        if db_path.exists():
            db_path.unlink()
    except Exception:
        pass

def test_scenario(env_val: str | None, initial_orgs: int, desc: str) -> tuple[bool, str]:
    """
    Executes init_b2b_database() against an isolated test database under specific environment conditions.
    Returns (seeded: bool, detail: str).
    """
    test_db = create_isolated_test_db()
    
    # Setup initial organizations if requested
    if initial_orgs > 0:
        os.environ["APP_ENV"] = "production"
        gari_db_config.set_custom_database_path(test_db)
        gari_b2b.init_b2b_database()
        
        with sqlite3.connect(str(test_db)) as conn:
            for i in range(initial_orgs):
                conn.execute(
                    "INSERT INTO organizations (name, slug, owner_id, plan_id, status) VALUES (?, ?, ?, ?, ?);",
                    (f"Pre-existing Org {i}", f"org-slug-{i}", 1, "pilot", "active")
                )
            conn.commit()
        gari_db_config.set_custom_database_path(None)
            
    # Set environment variables for target test
    for var in ["APP_ENV", "ENVIRONMENT", "GARI_ENV"]:
        if var in os.environ:
            del os.environ[var]
            
    if env_val is not None:
        os.environ["APP_ENV"] = env_val
        os.environ["ENVIRONMENT"] = env_val
        os.environ["GARI_ENV"] = env_val

    try:
        # If env is invalid, set_custom_database_path or init_b2b_database will raise ValueError
        gari_db_config.set_custom_database_path(test_db)
        gari_b2b.init_b2b_database()
    except ValueError as val_err:
        # Fail-closed behavior on unrecognized environment
        return False, f"Fail-closed rejected invalid environment with ValueError: {val_err}"
    finally:
        gari_db_config.set_custom_database_path(None)
    
    try:
        # Verify result in test_db
        with sqlite3.connect(str(test_db)) as conn:
            c = conn.cursor()
            c.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name='organizations';")
            has_table = c.fetchone()[0] > 0
            if not has_table:
                return False, "organizations table not created"
            
            c.execute("SELECT count(*) FROM organizations WHERE slug='htx-ba-vi';")
            has_demo_org = c.fetchone()[0] > 0
            
            c.execute("SELECT count(*) FROM users WHERE email='admin@gari.vn' OR email='farmer7@bavi.coop';")
            demo_users_count = c.fetchone()[0]
            
            c.execute("SELECT count(*) FROM api_keys WHERE key_name LIKE '%Trạm quan trắc%';")
            demo_keys_count = c.fetchone()[0]
            
        seeded = has_demo_org or (demo_users_count > 0) or (demo_keys_count > 0)
        return seeded, f"has_demo_org={has_demo_org}, demo_users={demo_users_count}, demo_keys={demo_keys_count}"
    finally:
        safe_cleanup(test_db)

def run_b2b_guard_suite():
    print("\n" + "=" * 70)
    print("GARI PHASE 3.5H.8.3 — B2B SEED ENVIRONMENT GUARD TEST SUITE")
    print("=" * 70 + "\n")
    
    results = []
    
    # 1. Production with 0 organizations (CRITICAL BLOCKER TEST)
    seeded, detail = test_scenario("production", 0, "Production with 0 orgs")
    passed = not seeded
    results.append(("Scenario 1: Production (0 orgs) -> NO SEED", passed, detail))
    
    # 2. Production with 399 organizations
    seeded, detail = test_scenario("production", 399, "Production with 399 orgs")
    passed = not seeded
    results.append(("Scenario 2: Production (399 orgs) -> NO SEED", passed, detail))
    
    # 3. Preview with 0 organizations
    seeded, detail = test_scenario("preview", 0, "Preview with 0 orgs")
    passed = seeded
    results.append(("Scenario 3: Preview (0 orgs) -> SEED ALLOWED", passed, detail))
    
    # 4. Development with 0 organizations
    seeded, detail = test_scenario("development", 0, "Development with 0 orgs")
    passed = seeded
    results.append(("Scenario 4: Development (0 orgs) -> SEED ALLOWED", passed, detail))
    
    # 5. Test with 0 organizations
    seeded, detail = test_scenario("test", 0, "Test with 0 orgs")
    passed = seeded
    results.append(("Scenario 5: Test (0 orgs) -> SEED ALLOWED", passed, detail))
    
    # 6. Unknown environment with 0 organizations
    seeded, detail = test_scenario("unrecognized_custom_env", 0, "Unknown environment")
    passed = not seeded
    results.append(("Scenario 6: Unknown Environment (0 orgs) -> NO SEED (Fail-Closed)", passed, detail))
    
    # 7. Missing environment with 0 organizations
    seeded, detail = test_scenario(None, 0, "Missing environment")
    passed = not seeded
    results.append(("Scenario 7: Missing Environment (0 orgs) -> NO SEED (Fail-Closed)", passed, detail))

    # 8. Idempotency: Multiple calls in Preview environment do not duplicate data
    test_db = create_isolated_test_db()
    os.environ["APP_ENV"] = "preview"
    gari_db_config.set_custom_database_path(test_db)
    try:
        gari_b2b.init_b2b_database()
        gari_b2b.init_b2b_database()
        gari_b2b.init_b2b_database()
        with sqlite3.connect(str(test_db)) as conn:
            c = conn.cursor()
            c.execute("SELECT count(*) FROM organizations WHERE slug='htx-ba-vi';")
            count = c.fetchone()[0]
        passed = (count == 1)
        results.append(("Scenario 8: Idempotency (3x calls in Preview) -> Exactly 1 record", passed, f"count={count}"))
    finally:
        gari_db_config.set_custom_database_path(None)
        safe_cleanup(test_db)
            
    # 9. Direct Guard Function Unit Verification
    os.environ["APP_ENV"] = "production"
    guard_prod = gari_b2b.is_b2b_demo_seed_allowed()
    os.environ["APP_ENV"] = "preview"
    guard_prev = gari_b2b.is_b2b_demo_seed_allowed()
    if "APP_ENV" in os.environ:
        del os.environ["APP_ENV"]
    guard_missing = gari_b2b.is_b2b_demo_seed_allowed()
    guard_ok = (guard_prod is False) and (guard_prev is True) and (guard_missing is False)
    results.append(("Scenario 9: is_b2b_demo_seed_allowed() Unit Verification", guard_ok, f"prod={guard_prod}, prev={guard_prev}, missing={guard_missing}"))

    # 10. Verify Production Database is Bit-for-Bit Untouched
    with open(PROD_DB_PATH, "rb") as f:
        current_hash = hashlib.sha256(f.read()).hexdigest()
    passed = (current_hash == PROD_DB_HASH)
    results.append(("Scenario 10: Production DB Integrity Checksum Bit-for-Bit Match", passed, f"hash={current_hash[:16]}..."))

    # Print summary
    all_passed = True
    for name, passed, detail in results:
        status = "PASS" if passed else "FAIL"
        print(f"[{status}] {name}")
        if not passed:
            print(f"       Details: {detail}")
            all_passed = False
            
    print("\n" + "=" * 70)
    if all_passed:
        print(f"RESULTS: {len(results)}/{len(results)} PASSED | 0 FAILED")
        print("=" * 70)
        return 0
    else:
        print(f"RESULTS: FAILED TESTS DETECTED!")
        print("=" * 70)
        return 1

if __name__ == "__main__":
    sys.exit(run_b2b_guard_suite())
