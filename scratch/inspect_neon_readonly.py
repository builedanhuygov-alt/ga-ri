import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

neon_url = None
if os.path.exists('.env.local'):
    with open('.env.local', 'r', encoding='utf-8') as f:
        for line in f:
            if line.startswith('DATABASE_URL='):
                neon_url = line.split('=', 1)[1].strip().strip('"').strip("'")
                break

if not neon_url:
    print("BLOCKED: DATABASE_URL not found in .env.local")
    sys.exit(1)

try:
    import psycopg2
    with psycopg2.connect(neon_url) as conn:
        with conn.cursor() as cur:
            # Query existing public tables
            cur.execute("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public'
                ORDER BY table_name;
            """)
            tables = cur.fetchall()
            print(f"=== NEON POSTGRESQL TABLES ({len(tables)}) ===")
            for t in tables:
                tname = t[0]
                cur.execute(f"SELECT count(*) FROM \"{tname}\";")
                cnt = cur.fetchone()[0]
                print(f"Table '{tname}': {cnt} rows")

            # Check users in Neon
            print("\n=== USERS IN NEON ===")
            cur.execute("SELECT id, email, account_type, is_active, is_verified, created_at FROM users;")
            users = cur.fetchall()
            for u in users:
                print(f"  Neon User: {u}")

            # Check sessions in Neon
            print("\n=== SESSIONS IN NEON ===")
            cur.execute("SELECT id, user_id, expires_at, created_at, revoked_at FROM sessions;")
            sessions = cur.fetchall()
            for s in sessions:
                print(f"  Neon Session: {s}")

except Exception as e:
    print(f"ERROR connecting to Neon: {e}")
    sys.exit(1)
