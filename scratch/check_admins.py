import sqlite3
import psycopg2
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
    print("--- SQLite Admin Users ---")
    if Path("leaf_diseases.db").exists():
        conn = sqlite3.connect("leaf_diseases.db")
        c = conn.cursor()
        c.execute("SELECT id, email, account_type, is_admin FROM users WHERE account_type = 'admin' OR is_admin = 1 LIMIT 5")
        for r in c.fetchall():
            print("SQLite:", r)

    print("\n--- Neon PostgreSQL Admin Users ---")
    db_url = get_db_url()
    if db_url:
        conn = psycopg2.connect(db_url)
        c = conn.cursor()
        c.execute("SELECT id, email, account_type FROM users WHERE account_type = 'admin' LIMIT 5")
        for r in c.fetchall():
            print("Neon:", r)

if __name__ == "__main__":
    main()
