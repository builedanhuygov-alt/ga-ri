import os
import sys
import glob
import sqlite3
import hashlib
from pathlib import Path
from datetime import datetime

root = Path(__file__).resolve().parent.parent
db_dir = root / "database"
active_db = db_dir / "disease_detector.db"

def get_hash(p: Path) -> str:
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()

print("="*70)
print("PRODUCTION DB FORENSIC AUDIT")
print("="*70)

# 1. Hashes of all disease_detector*.db* files
print("\n[1] Checksums of Database and Backup Files:")
backups = glob.glob(str(db_dir / "disease_detector*"))
for b in sorted(backups):
    bp = Path(b)
    if bp.is_file():
        h = get_hash(bp)
        st = bp.stat()
        mtime = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
        print(f"  {bp.name:45} | Size: {st.st_size:10} | mtime: {mtime} | SHA256: {h}")

# 2. Bit-for-bit comparison against backup_pre_3_5h_3_2
bak_ref = db_dir / "disease_detector.db.backup_pre_3_5h_3_2"
if bak_ref.exists():
    with open(active_db, "rb") as f1, open(bak_ref, "rb") as f2:
        b1 = f1.read()
        b2 = f2.read()
    if b1 == b2:
        print("\n[2] Exact Bit-for-Bit Match:")
        print("  active_db == database/disease_detector.db.backup_pre_3_5h_3_2: TRUE (100% identical)")
    else:
        print("\n[2] Bit-for-Bit MISMATCH against backup_pre_3_5h_3_2!")
        diffs = [i for i in range(min(len(b1), len(b2))) if b1[i] != b2[i]]
        print(f"  Byte differences count: {len(diffs)}")

# 3. Read-Only SQLite Inspection
print("\n[3] SQLite Read-Only Integrity & Schema Verification:")
uri = f"file:{active_db.as_posix()}?mode=ro"
conn = sqlite3.connect(uri, uri=True)
cur = conn.cursor()

# Integrity
cur.execute("PRAGMA integrity_check;")
integ = cur.fetchall()
print(f"  PRAGMA integrity_check: {integ}")

# Foreign keys pragma
cur.execute("PRAGMA foreign_keys;")
fk = cur.fetchone()[0]
print(f"  PRAGMA foreign_keys: {fk}")

# Journal mode
cur.execute("PRAGMA journal_mode;")
jm = cur.fetchone()[0]
print(f"  PRAGMA journal_mode: {jm}")

# Tables, row counts, indexes, triggers
cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;")
tables = [r[0] for r in cur.fetchall() if not r[0].startswith("sqlite_")]
print(f"\n[4] Total User Tables: {len(tables)}")

table_stats = []
for t in tables:
    try:
        cur.execute(f"SELECT COUNT(*) FROM `{t}`;")
        cnt = cur.fetchone()[0]
        table_stats.append((t, cnt))
    except Exception as e:
        table_stats.append((t, f"ERR: {e}"))

# Display row counts
for t, cnt in table_stats:
    if cnt != 0:
        print(f"  {t:35} : {cnt} rows")

cur.execute("SELECT count(*) FROM sqlite_master WHERE type='index';")
index_count = cur.fetchone()[0]
cur.execute("SELECT count(*) FROM sqlite_master WHERE type='trigger';")
trigger_count = cur.fetchone()[0]

print(f"\n[5] Structural Metadata:")
print(f"  Total Indexes : {index_count}")
print(f"  Total Triggers: {trigger_count}")

# Check idempotency_records specifically
cur.execute("SELECT count(*) FROM idempotency_records;")
idem_count = cur.fetchone()[0]
print(f"  idempotency_records row count: {idem_count} (Expected: 29)")

conn.close()

# 4. Check for WAL and SHM files
wal_file = active_db.parent / (active_db.name + "-wal")
shm_file = active_db.parent / (active_db.name + "-shm")
print("\n[6] WAL / SHM Status:")
print(f"  WAL file exists: {wal_file.exists()}")
print(f"  SHM file exists: {shm_file.exists()}")
