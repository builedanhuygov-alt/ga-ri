import sqlite3
from pathlib import Path

prev_db = Path("database/disease_detector_preview.db")
assert prev_db.exists(), "Preview DB does not exist!"

conn = sqlite3.connect(f"file:{prev_db.as_posix()}?mode=ro", uri=True)
cur = conn.cursor()

cur.execute("PRAGMA integrity_check;")
print("Preview integrity:", cur.fetchall())

cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;")
tables = [r[0] for r in cur.fetchall() if not r[0].startswith("sqlite_")]
print(f"Preview tables count: {len(tables)}")

for t in ["users", "user_sessions", "payment_orders", "subscriptions", "idempotency_records", "user_quotas"]:
    if t in tables:
        cur.execute(f"SELECT count(*) FROM `{t}`;")
        cnt = cur.fetchone()[0]
        print(f"  {t:25}: {cnt} rows")
        if t == "users":
            cur.execute(f"SELECT id, email, full_name, account_type FROM `{t}`;")
            for u in cur.fetchall():
                print(f"    user: id={u[0]}, email={ascii(u[1])}, name={ascii(u[2])}, account_type={ascii(u[3])}")

conn.close()
