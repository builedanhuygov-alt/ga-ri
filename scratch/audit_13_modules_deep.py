import os
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))

modules_to_audit = [
    "gari_config", "gari_database", "gari_quota", "gari_idempotency",
    "gari_b2b", "gari_billing_adapter", "gari_entitlements", "gari_firebase",
    "gari_payment", "gari_plans", "gari_privacy", "gari_revenue", "gari_vouchers"
]

print("="*70)
print("DEEP AUDIT OF 13 BACKEND MODULES")
print("="*70)

import importlib

# 1. Inspect Module Attributes in Default (Development) Mode
os.environ["APP_ENV"] = "development"
import gari_db_config

for mod_name in modules_to_audit:
    m = importlib.import_module(mod_name)
    has_getattr = hasattr(m, "__getattr__")
    has_get_conn = hasattr(m, "get_connection") or hasattr(m, "get_db_connection")
    conn_fn_name = "get_connection" if hasattr(m, "get_connection") else ("get_db_connection" if hasattr(m, "get_db_connection") else "None")
    db_path_val = getattr(m, "DB_PATH", getattr(m, "DATABASE_PATH", getattr(m, "DEFAULT_DB_PATH", None)))
    
    print(f"\n[{mod_name}]")
    print(f"  Connection function : {conn_fn_name}")
    print(f"  Has __getattr__     : {has_getattr}")
    print(f"  Resolved DB Path    : {db_path_val.name if isinstance(db_path_val, Path) else db_path_val}")

# 2. Test Isolation Guard on Monkey-Patching in Preview
print("\n" + "="*70)
print("TESTING MONKEY-PATCHING IN PREVIEW ENVIRONMENT")
print("="*70)

os.environ["APP_ENV"] = "preview"
# Try monkey-patching gari_database.DATABASE_PATH to PROD_DB_PATH
import gari_database
gari_database.DATABASE_PATH = gari_db_config.PROD_DB_PATH

try:
    path = gari_db_config.get_database_path()
    print("CRITICAL BREACH: Monkey-patching Prod DB path in preview was NOT blocked!")
except RuntimeError as exc:
    print("SUCCESS: Monkey-patching Prod DB path in preview threw expected error:")
    print(f"  {exc}")
finally:
    # Clean up
    if hasattr(gari_database, "DATABASE_PATH"):
        del gari_database.DATABASE_PATH
