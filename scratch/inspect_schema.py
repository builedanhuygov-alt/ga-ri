import sys
sys.path.insert(0, '.')
import gari_database

db = gari_database.GariDatabase()
print('DB Type:', 'Postgres' if db.use_postgres else 'SQLite')
with db.get_cursor() as cur:
    if db.use_postgres:
        cur.execute("SELECT column_name, data_type FROM information_schema.columns WHERE table_name = 'farms' ORDER BY ordinal_position;")
        print('\n=== FARMS columns ===')
        for col, dt in cur.fetchall():
            print(f"  {col}: {dt}")
        cur.execute("SELECT column_name, data_type FROM information_schema.columns WHERE table_name = 'cultivation_tasks' ORDER BY ordinal_position;")
        print('\n=== CULTIVATION_TASKS columns ===')
        for col, dt in cur.fetchall():
            print(f"  {col}: {dt}")
    else:
        cur.execute("PRAGMA table_info(farms);")
        print('\n=== FARMS columns ===')
        for row in cur.fetchall():
            print(f"  {row[1]}: {row[2]}")
        cur.execute("PRAGMA table_info(cultivation_tasks);")
        print('\n=== CULTIVATION_TASKS columns ===')
        for row in cur.fetchall():
            print(f"  {row[1]}: {row[2]}")
