"""
Scratch script to patch all 12 remaining modules to use gari_db_config.
Backups exist as *.backup_pre_3_5h_7.
"""
import sys
from pathlib import Path

def patch_file(filepath: Path, search_block: str, replace_block: str):
    content = filepath.read_text(encoding='utf-8')
    # Normalize line endings for replacement search
    c_norm = content.replace('\r\n', '\n')
    s_norm = search_block.replace('\r\n', '\n')
    r_norm = replace_block.replace('\r\n', '\n')
    
    if s_norm not in c_norm:
        raise ValueError(f"Search block not found in {filepath.name}")
    
    new_c_norm = c_norm.replace(s_norm, r_norm, 1)
    # Detect original line ending
    ending = '\r\n' if '\r\n' in content else '\n'
    if ending == '\r\n':
        new_c = new_c_norm.replace('\n', '\r\n')
    else:
        new_c = new_c_norm
        
    filepath.write_text(new_c, encoding='utf-8')
    print(f"Successfully patched {filepath.name}")

root = Path(__file__).resolve().parent.parent

# 1. gari_database.py
s_database = """from typing import Any, Dict, List, Optional

logger = logging.getLogger("gari_database")

DB_PATH = Path(__file__).resolve().parent / "database" / "disease_detector.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR = Path(__file__).resolve().parent / "database" / "uploads"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=15.0)
    conn.row_factory = sqlite3.Row
    # SRE Production Hardening: WAL mode, referential integrity & concurrency protection
    try:
        cursor = conn.cursor()
        cursor.execute("PRAGMA journal_mode = WAL;")
        cursor.execute("PRAGMA busy_timeout = 5000;")
        cursor.execute("PRAGMA foreign_keys = ON;")
        cursor.execute("PRAGMA synchronous = NORMAL;")
    except Exception as pragma_exc:
        logger.warning("Could not set database PRAGMAs: %s", pragma_exc)
    return conn"""

r_database = """from typing import Any, Dict, List, Optional, Union

import gari_db_config

logger = logging.getLogger("gari_database")

UPLOADS_DIR = Path(__file__).resolve().parent / "database" / "uploads"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


def get_db_path() -> Path:
    \"\"\"Authoritative database path dynamically resolved from gari_db_config.\"\"\"
    return gari_db_config.get_database_path()


def __getattr__(name: str) -> Any:
    if name == "DB_PATH":
        return gari_db_config.get_database_path()
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")


def get_connection(db_path: Optional[Union[str, Path]] = None) -> sqlite3.Connection:
    \"\"\"Returns a hardened SQLite connection managed by gari_db_config.\"\"\"
    return gari_db_config.get_connection(db_path=db_path)"""

patch_file(root / "gari_database.py", s_database, r_database)

# 2. gari_quota.py
s_quota = """DB_PATH = Path(__file__).resolve().parent / "database" / "disease_detector.db"
_QUOTA_LOCK = threading.RLock()


def get_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=15.0)
    conn.row_factory = sqlite3.Row
    return conn"""

r_quota = """import gari_db_config

_QUOTA_LOCK = threading.RLock()


def get_db_path() -> Path:
    return gari_db_config.get_database_path()


def __getattr__(name: str) -> Any:
    if name == "DB_PATH":
        return gari_db_config.get_database_path()
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")


def get_db_connection(db_path: Optional[Any] = None) -> sqlite3.Connection:
    return gari_db_config.get_connection(db_path=db_path)"""

patch_file(root / "gari_quota.py", s_quota, r_quota)

# 3. gari_idempotency.py
s_idem = """DEFAULT_DB_PATH = Path(__file__).resolve().parent / "database" / "disease_detector.db"
_IDEMPOTENCY_LOCK = threading.RLock()
STALE_THRESHOLD_SECONDS = 30.0


class StaleOwnershipError(Exception):
    \"\"\"Raised when a worker attempts to update an idempotency record after losing ownership.\"\"\"
    pass


class PayloadMismatchError(Exception):
    \"\"\"Raised when an idempotency key is reused with a different request payload.\"\"\"
    pass


def get_db_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    target_path = str(db_path or DEFAULT_DB_PATH)
    conn = sqlite3.connect(target_path, timeout=20.0)
    conn.row_factory = sqlite3.Row
    return conn"""

r_idem = """import gari_db_config

_IDEMPOTENCY_LOCK = threading.RLock()
STALE_THRESHOLD_SECONDS = 30.0


class StaleOwnershipError(Exception):
    \"\"\"Raised when a worker attempts to update an idempotency record after losing ownership.\"\"\"
    pass


class PayloadMismatchError(Exception):
    \"\"\"Raised when an idempotency key is reused with a different request payload.\"\"\"
    pass


def get_db_path() -> Path:
    return gari_db_config.get_database_path()


def __getattr__(name: str) -> Any:
    if name in ("DEFAULT_DB_PATH", "DB_PATH"):
        return gari_db_config.get_database_path()
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")


def get_db_connection(db_path: Optional[Any] = None) -> sqlite3.Connection:
    return gari_db_config.get_connection(db_path=db_path)"""

patch_file(root / "gari_idempotency.py", s_idem, r_idem)

# 4. gari_b2b.py
s_b2b_header = 'DB_PATH = Path(__file__).resolve().parent / "database" / "disease_detector.db"'
r_b2b_header = """import gari_db_config


def __getattr__(name: str) -> Any:
    if name == "DB_PATH":
        return gari_db_config.get_database_path()
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")"""

s_b2b_conn = """def get_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=15.0)
    conn.row_factory = sqlite3.Row
    return conn"""

r_b2b_conn = """def get_db_connection(db_path: Optional[Any] = None) -> sqlite3.Connection:
    return gari_db_config.get_connection(db_path=db_path)"""

patch_file(root / "gari_b2b.py", s_b2b_header, r_b2b_header)
patch_file(root / "gari_b2b.py", s_b2b_conn, r_b2b_conn)

# 5. gari_billing_adapter.py
s_bill_header = 'DB_PATH = Path(__file__).resolve().parent / "database" / "disease_detector.db"'
r_bill_header = """import gari_db_config


def __getattr__(name: str) -> Any:
    if name == "DB_PATH":
        return gari_db_config.get_database_path()
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")"""

s_bill_conn = """def get_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=20.0)
    conn.row_factory = sqlite3.Row
    return conn"""

r_bill_conn = """def get_db_connection(db_path: Optional[Any] = None) -> sqlite3.Connection:
    return gari_db_config.get_connection(db_path=db_path)"""

patch_file(root / "gari_billing_adapter.py", s_bill_header, r_bill_header)
patch_file(root / "gari_billing_adapter.py", s_bill_conn, r_bill_conn)

# 6. gari_entitlements.py
s_ent_header = 'DB_PATH = Path(__file__).resolve().parent / "database" / "disease_detector.db"'
r_ent_header = """import gari_db_config


def __getattr__(name: str) -> Any:
    if name == "DB_PATH":
        return gari_db_config.get_database_path()
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")"""

s_ent_conn = """def get_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=20.0)
    conn.row_factory = sqlite3.Row
    return conn"""

r_ent_conn = """def get_db_connection(db_path: Optional[Any] = None) -> sqlite3.Connection:
    return gari_db_config.get_connection(db_path=db_path)"""

patch_file(root / "gari_entitlements.py", s_ent_header, r_ent_header)
patch_file(root / "gari_entitlements.py", s_ent_conn, r_ent_conn)

# 7. gari_firebase.py
s_fb = 'DB_PATH = ROOT_DIR / "database" / "disease_detector.db"'
r_fb = """import gari_db_config


def __getattr__(name: str) -> Any:
    if name == "DB_PATH":
        return gari_db_config.get_database_path()
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")"""

s_fb_conn = "with sqlite3.connect(str(DB_PATH), timeout=20.0) as conn:"
r_fb_conn = "with gari_db_config.get_connection() as conn:"

patch_file(root / "gari_firebase.py", s_fb, r_fb)
patch_file(root / "gari_firebase.py", s_fb_conn, r_fb_conn)

# 8. gari_payment.py
s_pay_header = 'DB_PATH = Path(__file__).resolve().parent / "database" / "disease_detector.db"'
r_pay_header = """import gari_db_config


def __getattr__(name: str) -> Any:
    if name == "DB_PATH":
        return gari_db_config.get_database_path()
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")"""

s_pay_conn = """def get_db_connection() -> sqlite3.Connection:
    \"\"\"
    Thread-safe connection retrieval with WAL mode and sensible timeouts.
    \"\"\"
    conn = sqlite3.connect(str(DB_PATH), timeout=20.0)
    conn.row_factory = sqlite3.Row
    return conn"""

r_pay_conn = """def get_db_connection(db_path: Optional[Any] = None) -> sqlite3.Connection:
    \"\"\"
    Thread-safe connection retrieval managed by gari_db_config.
    \"\"\"
    return gari_db_config.get_connection(db_path=db_path)"""

patch_file(root / "gari_payment.py", s_pay_header, r_pay_header)
patch_file(root / "gari_payment.py", s_pay_conn, r_pay_conn)

# 9. gari_plans.py
s_plan_header = 'DB_PATH = Path(__file__).resolve().parent / "database" / "disease_detector.db"'
r_plan_header = """import gari_db_config


def __getattr__(name: str) -> Any:
    if name == "DB_PATH":
        return gari_db_config.get_database_path()
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")"""

s_plan_conn = """def get_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=15.0)
    conn.row_factory = sqlite3.Row
    return conn"""

r_plan_conn = """def get_db_connection(db_path: Optional[Any] = None) -> sqlite3.Connection:
    return gari_db_config.get_connection(db_path=db_path)"""

patch_file(root / "gari_plans.py", s_plan_header, r_plan_header)
patch_file(root / "gari_plans.py", s_plan_conn, r_plan_conn)

# 10. gari_privacy.py
s_priv_header = 'DB_PATH = Path(__file__).resolve().parent / "database" / "disease_detector.db"'
r_priv_header = """import gari_db_config


def __getattr__(name: str) -> Any:
    if name == "DB_PATH":
        return gari_db_config.get_database_path()
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")"""

s_priv_conn = """def get_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=15.0)
    conn.row_factory = sqlite3.Row
    return conn"""

r_priv_conn = """def get_db_connection(db_path: Optional[Any] = None) -> sqlite3.Connection:
    return gari_db_config.get_connection(db_path=db_path)"""

patch_file(root / "gari_privacy.py", s_priv_header, r_priv_header)
patch_file(root / "gari_privacy.py", s_priv_conn, r_priv_conn)

# 11. gari_revenue.py
s_rev_header = 'DB_PATH = Path(__file__).resolve().parent / "database" / "disease_detector.db"'
r_rev_header = """import gari_db_config


def __getattr__(name: str) -> Any:
    if name == "DB_PATH":
        return gari_db_config.get_database_path()
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")"""

s_rev_conn = """def get_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=15.0)
    conn.row_factory = sqlite3.Row
    return conn"""

r_rev_conn = """def get_db_connection(db_path: Optional[Any] = None) -> sqlite3.Connection:
    return gari_db_config.get_connection(db_path=db_path)"""

patch_file(root / "gari_revenue.py", s_rev_header, r_rev_header)
patch_file(root / "gari_revenue.py", s_rev_conn, r_rev_conn)

# 12. gari_vouchers.py
s_vouch_header = 'DB_PATH = Path(__file__).resolve().parent / "database" / "disease_detector.db"'
r_vouch_header = """import gari_db_config


def __getattr__(name: str) -> Any:
    if name == "DB_PATH":
        return gari_db_config.get_database_path()
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")"""

s_vouch_conn = """def get_db_connection() -> sqlite3.Connection:
    # Set timeout to 20s for concurrent writes
    conn = sqlite3.connect(str(DB_PATH), timeout=20.0)
    conn.row_factory = sqlite3.Row
    return conn"""

r_vouch_conn = """def get_db_connection(db_path: Optional[Any] = None) -> sqlite3.Connection:
    return gari_db_config.get_connection(db_path=db_path)"""

patch_file(root / "gari_vouchers.py", s_vouch_header, r_vouch_header)
patch_file(root / "gari_vouchers.py", s_vouch_conn, r_vouch_conn)

print("All 12 modules successfully patched!")
