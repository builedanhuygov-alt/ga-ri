import sqlite3

conn = sqlite3.connect('database/disease_detector.db')
cursor = conn.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('diagnoses', 'user_quotas', 'idempotency_records')")
tables = [r[0] for r in cursor.fetchall()]
print("Tables found in database/disease_detector.db:", tables)

for t in tables:
    cursor.execute(f"PRAGMA table_info({t})")
    cols = [r[1] for r in cursor.fetchall()]
    print(f"  {t} columns ({len(cols)}):", cols[:8], "...")
conn.close()
