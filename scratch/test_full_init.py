import sys
sys.path.insert(0, ".")
import sqlite3
import os
from pathlib import Path

import gari_db_config
test_db = Path("scratch/test_init_full.db")
if test_db.exists():
    test_db.unlink()

# Set test environment
os.environ["APP_ENV"] = "test"
gari_db_config.set_custom_database_path(test_db)

# Pre-populate base schema
conn = sqlite3.connect(str(test_db))
with open("database/schema.sql", "r", encoding="utf-8") as f:
    conn.executescript(f.read())
conn.close()

# Now run gari_database.init_database()
import gari_database
gari_database.init_database()

conn = sqlite3.connect(str(test_db))
cur = conn.cursor()
cur.execute("SELECT count(*) FROM sqlite_master WHERE type='table';")
print("Total tables after init_database:", cur.fetchone()[0])
conn.close()

if test_db.exists():
    test_db.unlink()
