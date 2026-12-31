import os
import sys
import json
import sqlite3
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
ROOT_DIR = Path(__file__).resolve().parent.parent

report = {}

# 1. PHP BAN CHECK
php_files = []
ignored_dirs = {".git", ".venv", "node_modules", "models", "dataset", "brain", "__pycache__"}
for root, dirs, files in os.walk(ROOT_DIR):
    dirs[:] = [d for d in dirs if d not in ignored_dirs]
    for f in files:
        if f.lower().endswith((".php", ".phtml", ".php3", ".php4", ".php5", ".phps")):
            php_files.append(os.path.join(root, f))
report["php_files_found"] = php_files

# 2. FRONTEND ENTRYPOINTS AUDIT
fe2_dir = ROOT_DIR / "frontend2"
fe2_pages = sorted([f.name for f in fe2_dir.glob("*.html")])
report["frontend_pages"] = fe2_pages

# 3. VERCEL REWRITES & HEADERS
vercel_json_path = ROOT_DIR / "vercel.json"
if vercel_json_path.exists():
    with open(vercel_json_path, "r", encoding="utf-8") as f:
        vcfg = json.load(f)
        report["vercel_regions"] = vcfg.get("regions", [])
        report["vercel_functions"] = vcfg.get("functions", {})
        report["vercel_rewrites_count"] = len(vcfg.get("rewrites", []))
        report["vercel_routes_sample"] = [r["source"] for r in vcfg.get("rewrites", [])[:15]]

# 4. BACKEND API INVENTORY (FastAPI & Serverless)
# Scan auth-server routes
auth_routes = []
auth_routes_dir = ROOT_DIR / "auth-server" / "app" / "routes"
if auth_routes_dir.exists():
    auth_routes = [f.stem for f in auth_routes_dir.glob("*.py") if f.name != "__init__.py"]
report["auth_server_route_modules"] = auth_routes

# 5. DATABASE SCHEMA INVENTORY (Read-only)
sqlite_path = ROOT_DIR / "database" / "disease_detector.db"
sqlite_tables = {}
if sqlite_path.exists():
    conn = sqlite3.connect(str(sqlite_path))
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [r[0] for r in cur.fetchall()]
    for t in tables:
        cur.execute(f"PRAGMA table_info({t})")
        cols = [c[1] for c in cur.fetchall()]
        cur.execute(f"SELECT COUNT(*) FROM {t}")
        cnt = cur.fetchone()[0]
        sqlite_tables[t] = {"columns_count": len(cols), "columns": cols, "rows_count": cnt}
    conn.close()
report["sqlite_tables"] = sqlite_tables

# 6. NEON POSTGRESQL CHECK (Read-only)
neon_tables = {}
db_url = None
if (ROOT_DIR / ".env.local").exists():
    with open(ROOT_DIR / ".env.local", "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("DATABASE_URL="):
                db_url = line.split("=", 1)[1].strip().strip('"').strip("'")
                break

if db_url:
    try:
        import psycopg2
        conn_pg = psycopg2.connect(db_url, connect_timeout=8)
        cur_pg = conn_pg.cursor()
        cur_pg.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public' 
            ORDER BY table_name;
        """)
        pg_tbls = [r[0] for r in cur_pg.fetchall()]
        for t in pg_tbls:
            cur_pg.execute(f"SELECT COUNT(*) FROM {t};")
            cnt = cur_pg.fetchone()[0]
            cur_pg.execute(f"SELECT column_name FROM information_schema.columns WHERE table_name = '{t}';")
            cols = [c[0] for c in cur_pg.fetchall()]
            neon_tables[t] = {"columns_count": len(cols), "columns": cols, "rows_count": cnt}
        conn_pg.close()
        report["neon_status"] = "connected"
        report["neon_tables"] = neon_tables
    except Exception as exc:
        report["neon_status"] = f"error: {exc}"
else:
    report["neon_status"] = "no_credentials"

# 7. AI MODELS INVENTORY
models_dir = ROOT_DIR / "models"
models_list = []
if models_dir.exists():
    for m in models_dir.glob("*"):
        if m.is_dir():
            files = list(m.glob("*"))
            models_list.append({"name": m.name, "type": "directory", "file_count": len(files)})
        else:
            models_list.append({"name": m.name, "type": "file", "size_mb": round(m.stat().st_size / (1024*1024), 2)})
report["models_count"] = len(models_list)
report["models_inventory"] = models_list

# 8. ENVIRONMENT CONFIGURATION KEYS (NAMES ONLY - NO VALUES)
env_keys = []
if (ROOT_DIR / ".env.local").exists():
    with open(ROOT_DIR / ".env.local", "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k = line.split("=", 1)[0].strip()
                env_keys.append(k)
report["configured_env_var_names"] = env_keys

with open("scratch/e00_audit_summary.json", "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False)

print("[+] E00 Baseline Audit generated successfully at scratch/e00_audit_summary.json")
