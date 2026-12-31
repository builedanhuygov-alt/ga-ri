import psycopg2

env = {}
with open('.env.local', 'r', encoding='utf-8') as f:
    for line in f:
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            k, v = line.split('=', 1)
            env[k.strip()] = v.strip().strip('"').strip("'")

dsn = env.get('DATABASE_URL')
print("Connecting to Neon PostgreSQL...")
conn = psycopg2.connect(dsn)
cur = conn.cursor()
cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
tables = sorted([r[0] for r in cur.fetchall()])
print("Tables in Neon DB:", tables)

for t in ["users", "user_quotas", "security_events", "sessions"]:
    cur.execute(f"SELECT column_name, data_type FROM information_schema.columns WHERE table_name='{t}'")
    cols = cur.fetchall()
    print(f"Table '{t}' columns:", cols)

conn.close()
