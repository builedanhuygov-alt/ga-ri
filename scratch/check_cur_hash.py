import hashlib
import sqlite3

with open('database/disease_detector.db', 'rb') as f:
    h = hashlib.sha256(f.read()).hexdigest()
print('Current hash:', h)

with sqlite3.connect('database/disease_detector.db') as conn:
    cur = conn.cursor()
    cur.execute('SELECT count(*) FROM idempotency_records;')
    print('Idempotency count:', cur.fetchone()[0])
    cur.execute("SELECT count(*) FROM sqlite_master WHERE type='table';")
    print('Table count:', cur.fetchone()[0])
