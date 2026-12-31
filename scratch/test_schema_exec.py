import sqlite3
from pathlib import Path

db_test = Path('scratch/test_init.db')
if db_test.exists():
    db_test.unlink()

conn = sqlite3.connect(str(db_test))
with open('database/schema.sql', 'r', encoding='utf-8') as f:
    conn.executescript(f.read())

cur = conn.cursor()
cur.execute("SELECT count(*) FROM sqlite_master WHERE type='table';")
print('Tables created from schema.sql:', cur.fetchone()[0])
conn.close()
if db_test.exists():
    db_test.unlink()
