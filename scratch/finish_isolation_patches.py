"""
Scratch script to finish patching modules 8-12 to use gari_db_config.
"""
import sys
from pathlib import Path

def patch_file(filepath: Path, search_block: str, replace_block: str):
    content = filepath.read_text(encoding='utf-8')
    c_norm = content.replace('\r\n', '\n')
    s_norm = search_block.replace('\r\n', '\n')
    r_norm = replace_block.replace('\r\n', '\n')
    
    if s_norm not in c_norm:
        raise ValueError(f"Search block not found in {filepath.name}")
    
    new_c_norm = c_norm.replace(s_norm, r_norm, 1)
    ending = '\r\n' if '\r\n' in content else '\n'
    if ending == '\r\n':
        new_c = new_c_norm.replace('\n', '\r\n')
    else:
        new_c = new_c_norm
        
    filepath.write_text(new_c, encoding='utf-8')
    print(f"Successfully patched {filepath.name}")

root = Path(__file__).resolve().parent.parent

# 8. gari_payment.py (header was already patched, patch conn)
s_pay_conn = """def get_db_connection() -> sqlite3.Connection:
    \"\"\"Returns a SQLite connection with row access and WAL mode.\"\"\"
    conn = sqlite3.connect(str(DB_PATH), timeout=20.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn"""

r_pay_conn = """def get_db_connection(db_path: Optional[Any] = None) -> sqlite3.Connection:
    \"\"\"Returns a hardened SQLite connection managed by gari_db_config.\"\"\"
    return gari_db_config.get_connection(db_path=db_path)"""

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
    \"\"\"Return connection with row factory enabled.\"\"\"
    conn = sqlite3.connect(str(DB_PATH), timeout=20.0)
    conn.row_factory = sqlite3.Row
    return conn"""

r_vouch_conn = """def get_db_connection(db_path: Optional[Any] = None) -> sqlite3.Connection:
    return gari_db_config.get_connection(db_path=db_path)"""

patch_file(root / "gari_vouchers.py", s_vouch_header, r_vouch_header)
patch_file(root / "gari_vouchers.py", s_vouch_conn, r_vouch_conn)

print("Remaining modules successfully patched!")
