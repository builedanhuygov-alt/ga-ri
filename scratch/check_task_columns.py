import sys
sys.path.insert(0, '.')
import gari_database

with gari_database.get_connection() as conn:
    cursor = conn.cursor()
    cursor.execute("PRAGMA table_info(cultivation_tasks);")
    for r in cursor.fetchall():
        print(f"{r['name']}: {r['type']}")
