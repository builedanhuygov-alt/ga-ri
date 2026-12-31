import os
import psycopg2

db_url = ""
with open(".env.local", "r", encoding="utf-8") as f:
    for line in f:
        if line.startswith("DATABASE_URL="):
            db_url = line.split("=", 1)[1].strip().strip('"').strip("'")

conn = psycopg2.connect(db_url)
cur = conn.cursor()
cur.execute("SELECT id, email, full_name, account_type FROM users WHERE email = %s", ('farmer_nguyen@agritech.vn',))
print("Neon user:", cur.fetchall())
conn.close()
