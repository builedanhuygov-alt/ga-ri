import sqlite3
import os
import sys
import json

sys.stdout.reconfigure(encoding='utf-8')

db_path = 'database/disease_detector.db'
if not os.path.exists(db_path):
    print(f"ERROR: Database path not found: {db_path}")
    sys.exit(1)

stat = os.stat(db_path)
print(f"=== SQLITE FILE STATS ===")
print(f"Path: {os.path.abspath(db_path)}")
print(f"Size: {stat.st_size} bytes ({stat.st_size / 1024 / 1024:.2f} MB)")
print(f"Last Modified: {stat.st_mtime}")

# Open in URI read-only mode to guarantee no writes
conn = sqlite3.connect(f"file:{os.path.abspath(db_path)}?mode=ro", uri=True)
cursor = conn.cursor()

# 1. Integrity check
integrity = cursor.execute("PRAGMA integrity_check;").fetchall()
print(f"Integrity check: {integrity}")

# 2. List all tables
tables = cursor.execute("SELECT name, sql FROM sqlite_master WHERE type='table';").fetchall()
print(f"\nTotal tables in SQLite: {len(tables)}")
for name, sql in tables:
    count = cursor.execute(f"SELECT count(*) FROM \"{name}\";").fetchone()[0]
    print(f"Table '{name}': {count} rows")

# 3. Deep dive into user_quotas
print("\n=== USER_QUOTAS EVIDENCE ===")
user_quotas_schema = cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='user_quotas';").fetchone()
if user_quotas_schema:
    print(f"Schema: {user_quotas_schema[0]}")
    # Samples
    samples = cursor.execute("SELECT * FROM user_quotas LIMIT 5;").fetchall()
    print("Sample rows:")
    for s in samples:
        print(f"  {s}")
    
    # Breakdown of identifier types
    id_types = cursor.execute("""
        SELECT 
            CASE 
                WHEN client_identifier LIKE 'guest_%' THEN 'guest'
                WHEN client_identifier LIKE 'user_%' THEN 'user'
                ELSE 'other'
            END as id_type,
            COUNT(*),
            MIN(used_count),
            MAX(used_count),
            AVG(used_count)
        FROM user_quotas
        GROUP BY id_type;
    """).fetchall()
    print(f"Identifier breakdown: {id_types}")

    # Breakdown of quota_limit
    limit_breakdown = cursor.execute("""
        SELECT quota_limit, COUNT(*) 
        FROM user_quotas 
        GROUP BY quota_limit;
    """).fetchall()
    print(f"Quota limit breakdown: {limit_breakdown}")

    # Null / Invalid timestamp checks
    time_checks = cursor.execute("""
        SELECT 
            SUM(CASE WHEN cycle_start IS NULL THEN 1 ELSE 0 END),
            SUM(CASE WHEN cycle_end IS NULL THEN 1 ELSE 0 END),
            MIN(cycle_start),
            MAX(cycle_start),
            MIN(cycle_end),
            MAX(cycle_end)
        FROM user_quotas;
    """).fetchall()
    print(f"Timestamp analysis (null_start, null_end, min_start, max_start, min_end, max_end): {time_checks}")

# 4. Deep dive into user_subscriptions
print("\n=== USER_SUBSCRIPTIONS EVIDENCE ===")
subs_schema = cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='user_subscriptions';").fetchone()
if subs_schema:
    print(f"Schema: {subs_schema[0]}")
    
    # Plan breakdown
    plan_breakdown = cursor.execute("""
        SELECT plan_id, status, count(*) 
        FROM user_subscriptions 
        GROUP BY plan_id, status;
    """).fetchall()
    print(f"Subscription breakdown (plan, status, count): {plan_breakdown}")
    
    # Check distinct user_ids
    user_count = cursor.execute("SELECT COUNT(DISTINCT user_id) FROM user_subscriptions;").fetchone()[0]
    print(f"Distinct user_ids in user_subscriptions: {user_count}")

# 5. Check users table in SQLite vs Neon
print("\n=== USERS IN SQLITE ===")
users_schema = cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='users';").fetchone()
if users_schema:
    print(f"Users schema: {users_schema[0]}")
    u_count = cursor.execute("SELECT count(*) FROM users;").fetchone()[0]
    print(f"Total users in SQLite: {u_count}")
    # Sample users
    u_samples = cursor.execute("SELECT id, email, account_type, is_admin, is_active, created_at FROM users LIMIT 5;").fetchall()
    print("Sample SQLite users:")
    for u in u_samples:
        print(f"  {u}")

conn.close()
