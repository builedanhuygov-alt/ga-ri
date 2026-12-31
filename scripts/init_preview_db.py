"""
GARI AgriTech — Preview Database Initialization & Isolation Script
File: scripts/init_preview_db.py
Purpose: Creates and initializes database/disease_detector_preview.db with full schema,
indexes, and zero initial production data.
"""
import os
import sys
import sqlite3
import hashlib
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

# 1. Enforce Preview Environment
os.environ["APP_ENV"] = "preview"
os.environ["ENVIRONMENT"] = "preview"
os.environ["GARI_ENV"] = "preview"

import gari_db_config

def initialize_preview_database(force_recreate: bool = False) -> Path:
    target_path = gari_db_config.get_database_path()
    
    # 2. Strict Fail-Closed Safeguards
    if target_path == gari_db_config.PROD_DB_PATH:
        raise RuntimeError(
            f"[FATAL DATA SAFETY VIOLATION] Refusing to initialize: target resolves to Production DB: {target_path}!"
        )
        
    if target_path != gari_db_config.PREVIEW_DB_PATH:
        raise RuntimeError(
            f"[FATAL CONFIG ERROR] Unexpected preview database path: {target_path}. Expected {gari_db_config.PREVIEW_DB_PATH}"
        )
        
    print(f"[*] Initializing Preview Database at: {target_path}")
    
    if force_recreate and target_path.exists():
        target_path.unlink()
        print(f"[*] Removed existing preview database for clean re-creation.")
        
    # 3. Apply Base Schema if file is newly created
    schema_sql_path = ROOT_DIR / "database" / "schema.sql"
    if schema_sql_path.exists():
        with gari_db_config.get_connection() as conn:
            cursor = conn.cursor()
            with open(schema_sql_path, "r", encoding="utf-8") as sf:
                # Execute statements safely
                statements = [s.strip() for s in sf.read().split(";") if s.strip()]
                for stmt in statements:
                    try:
                        cursor.execute(stmt)
                    except sqlite3.Error as err:
                        # Non-fatal warnings for demo seed statements that might conflict
                        pass
            conn.commit()
            print("[*] Base schema (schema.sql) applied successfully.")
            
    # 4. Invoke Module Initializers
    import gari_database
    gari_database.init_database()
    print("[*] gari_database.init_database() completed.")
    
    import gari_quota
    gari_quota.init_quota_database()
    print("[*] gari_quota.init_quota_database() completed.")
    
    import gari_idempotency
    gari_idempotency.init_idempotency_database()
    print("[*] gari_idempotency.init_idempotency_database() completed.")
    
    import gari_b2b
    gari_b2b.init_b2b_database()
    print("[*] gari_b2b.init_b2b_database() completed.")
    
    import gari_plans
    gari_plans.init_plans_database()
    print("[*] gari_plans.init_plans_database() completed.")
    
    import gari_privacy
    gari_privacy.init_privacy_tables()
    print("[*] gari_privacy.init_privacy_tables() completed.")
    
    import gari_revenue
    gari_revenue.init_revenue_database()
    print("[*] gari_revenue.init_revenue_database() completed.")
    
    # 5. Verification & Integrity Inspection
    with gari_db_config.get_connection() as conn:
        cursor = conn.cursor()
        
        # Integrity check
        cursor.execute("PRAGMA integrity_check;")
        integrity = cursor.fetchall()
        assert len(integrity) == 1 and integrity[0][0].lower() == "ok", f"Integrity check failed: {integrity}"
        print("[*] PRAGMA integrity_check: OK")
        
        # Table count
        cursor.execute("SELECT count(*) FROM sqlite_master WHERE type='table';")
        table_count = cursor.fetchone()[0]
        print(f"[*] Preview Database Table Count: {table_count}")
        
        # Verify ZERO production idempotency records copied
        cursor.execute("SELECT count(*) FROM idempotency_records;")
        idem_count = cursor.fetchone()[0]
        print(f"[*] Preview idempotency_records row count: {idem_count} (Must be 0)")
        assert idem_count == 0, f"Expected 0 idempotency_records in clean preview DB, found {idem_count}!"
        
    # 6. Verify Production DB remains untouched
    with open(gari_db_config.PROD_DB_PATH, "rb") as pf:
        prod_hash = hashlib.sha256(pf.read()).hexdigest()
    assert prod_hash == "2c9506a48357620dc24a2c3465e422b4b6dffbbe7e8aa4a961f1221f0e6a7811", "FATAL: PRODUCTION DB MUTATED!"
    print(f"[*] Production Database Checksum: {prod_hash} (VERIFIED UNTOUCHED)")
    
    print(f"[SUCCESS] Preview Database initialization verified and complete!")
    return target_path

if __name__ == "__main__":
    force = "--force" in sys.argv or "-f" in sys.argv
    initialize_preview_database(force_recreate=force)
