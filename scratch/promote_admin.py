import psycopg2
import sqlite3
import os
from pathlib import Path

def get_db_url():
    db_url = os.environ.get("DATABASE_URL")
    if not db_url and Path(".env.local").exists():
        with open(".env.local", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("DATABASE_URL="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return db_url

def main():
    db_url = get_db_url()
    if db_url:
        conn_neon = psycopg2.connect(db_url)
        c_neon = conn_neon.cursor()
        c_neon.execute("UPDATE users SET account_type = 'admin' WHERE email = 'huy175209@gmail.com'")
        conn_neon.commit()
        print("Neon rows updated:", c_neon.rowcount)

    if Path("leaf_diseases.db").exists():
        conn_sql = sqlite3.connect("leaf_diseases.db")
        c_sql = conn_sql.cursor()
        c_sql.execute("UPDATE users SET account_type = 'admin', is_admin = 1 WHERE email = 'huy175209@gmail.com'")
        conn_sql.commit()
        print("SQLite rows updated:", c_sql.rowcount)

if __name__ == "__main__":
    main()
