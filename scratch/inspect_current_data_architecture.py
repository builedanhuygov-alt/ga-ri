import sqlite3
import os
import json

conn = sqlite3.connect('database/disease_detector.db')
cursor = conn.cursor()

tables = cursor.execute("""
    SELECT name, sql FROM sqlite_master 
    WHERE type='table' AND name IN ('user_quotas', 'user_subscriptions', 'users', 'sessions', 'disease_history', 'diagnoses', 'security_events')
""").fetchall()

for t, sql in tables:
    print(f"=== SQLITE TABLE: {t} ===")
    print(sql)
    print()

# Check sample row count in user_quotas
q_count = cursor.execute("SELECT count(*) FROM user_quotas").fetchone()[0]
print(f"user_quotas row count: {q_count}")

sub_count = cursor.execute("SELECT count(*) FROM user_subscriptions").fetchone()[0]
print(f"user_subscriptions row count: {sub_count}")

# Check Neon PostgreSQL schema if DATABASE_URL is accessible
neon_url = None
if os.path.exists('.env.local'):
    with open('.env.local', 'r', encoding='utf-8') as f:
        for line in f:
            if line.startswith('DATABASE_URL='):
                neon_url = line.split('=', 1)[1].strip().strip('"').strip("'")
                break

if neon_url:
    try:
        import psycopg2
        with psycopg2.connect(neon_url) as pconn:
            with pconn.cursor() as pcur:
                pcur.execute("""
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = 'public'
                """)
                ntables = pcur.fetchall()
                print("\n=== NEON POSTGRESQL TABLES ===")
                for nt in ntables:
                    tname = nt[0]
                    pcur.execute(f"""
                        SELECT column_name, data_type, is_nullable 
                        FROM information_schema.columns 
                        WHERE table_name = '{tname}'
                        ORDER BY ordinal_position
                    """)
                    cols = pcur.fetchall()
                    print(f"\nTable {tname}:")
                    for c in cols:
                        print(f"  - {c[0]} ({c[1]}, nullable={c[2]})")
    except Exception as e:
        print(f"Neon inspection note: {e}")
