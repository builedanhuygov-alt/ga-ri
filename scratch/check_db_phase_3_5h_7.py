import hashlib, os, sqlite3

db_path = 'database/disease_detector.db'
backup_path = 'database/disease_detector.db.backup_pre_3_5h_3_2'

with open(db_path, 'rb') as f:
    act_hash = hashlib.sha256(f.read()).hexdigest()
print('Active DB SHA-256:', act_hash)

with open(backup_path, 'rb') as f:
    bkp_hash = hashlib.sha256(f.read()).hexdigest()
print('Backup DB SHA-256:', bkp_hash)

conn = sqlite3.connect(db_path)
c = conn.cursor()
c.execute('PRAGMA integrity_check')
print('Integrity:', c.fetchone()[0])
c.execute('SELECT COUNT(*) FROM idempotency_records')
print('idempotency_records count:', c.fetchone()[0])

tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
print('Total tables:', len(tables))

table_counts = {}
for t in tables:
    try:
        cnt = c.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        table_counts[t] = cnt
    except Exception as e:
        table_counts[t] = str(e)

key_tables = ['idempotency_records', 'user_quotas', 'diagnoses', 'users', 'subscription_usage', 'vouchers']
print('Key counts:', {k: table_counts.get(k) for k in key_tables if k in table_counts})
conn.close()
