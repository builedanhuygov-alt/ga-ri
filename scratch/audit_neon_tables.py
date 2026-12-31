import os
import psycopg2
import json

db_url = ""
with open(".env.local", "r", encoding="utf-8") as f:
    for line in f:
        if line.startswith("DATABASE_URL="):
            db_url = line.split("=", 1)[1].strip().strip('"').strip("'")

if not db_url:
    print("No DATABASE_URL found")
    exit(1)

conn = psycopg2.connect(db_url)
cur = conn.cursor()

cur.execute("""
    SELECT table_name 
    FROM information_schema.tables 
    WHERE table_schema = 'public' 
    ORDER BY table_name;
""")
tables = [r[0] for r in cur.fetchall()]
print(f"Neon Public Tables ({len(tables)}):")
for t in tables:
    cur.execute(f"""
        SELECT column_name, data_type, is_nullable
        FROM information_schema.columns
        WHERE table_name = '{t}'
        ORDER BY ordinal_position;
    """)
    cols = cur.fetchall()
    col_str = ", ".join([f"{c[0]} ({c[1]})" for c in cols])
    print(f"  • {t}: {col_str}")

conn.close()
