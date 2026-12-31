import sqlite3
import json

with open('scratch/lingering_test_records_inventory.json', 'r', encoding='utf-8') as f:
    inventory = json.load(f)

if isinstance(inventory, dict):
    records = inventory.get('records', [])
else:
    records = inventory

print(f"Inventory total records: {len(records)}")
inv_keys = {r.get('idempotency_key') or r.get('key') for r in records}

conn = sqlite3.connect('database/disease_detector.db')
c = conn.cursor()
c.execute("SELECT id, idempotency_key, client_identifier, status, created_at FROM idempotency_records ORDER BY id ASC")
db_rows = c.fetchall()
conn.close()

print(f"Active DB total records: {len(db_rows)}")
db_keys = {r[1] for r in db_rows}

diff_in_inv_not_db = inv_keys - db_keys
diff_in_db_not_inv = db_keys - inv_keys

print(f"Keys in inventory but not DB: {len(diff_in_inv_not_db)}")
print(f"Keys in DB but not inventory: {len(diff_in_db_not_inv)}")

print("\nSample records in active DB:")
for r in db_rows[:5]:
    print("  ", r)
print("...\nLast records in active DB:")
for r in db_rows[-5:]:
    print("  ", r)
