import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))
import sqlite3
import gari_db_config

db_path = gari_db_config.get_database_path()
print(f"Database path: {db_path}")

conn = sqlite3.connect(db_path)
c = conn.cursor()
c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
tables = [row[0] for row in c.fetchall()]

print(f"\nTotal tables found: {len(tables)}\n")
print(f"{'Table Name':<35} | {'Row Count':>10}")
print("-" * 50)
for t in tables:
    try:
        c.execute(f'SELECT COUNT(*) FROM "{t}"')
        cnt = c.fetchone()[0]
        print(f"{t:<35} | {cnt:>10}")
    except Exception as e:
        print(f"{t:<35} | ERROR: {e}")
