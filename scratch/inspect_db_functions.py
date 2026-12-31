modules = [
    'gari_config.py', 'gari_database.py', 'gari_quota.py', 'gari_idempotency.py',
    'gari_b2b.py', 'gari_billing_adapter.py', 'gari_entitlements.py',
    'gari_firebase.py', 'gari_payment.py', 'gari_plans.py',
    'gari_privacy.py', 'gari_revenue.py', 'gari_vouchers.py'
]

for m in modules:
    print(f"=== {m} ===")
    with open(m, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    for i, line in enumerate(lines):
        if any(k in line for k in ['DB_PATH', 'DEFAULT_DB_PATH', 'DATABASE_PATH', 'def get_connection', 'def get_db_connection']):
            print(f"  Line {i+1}: {line.strip()}")
            # print next 3 lines if it's a def
            if line.strip().startswith('def '):
                for j in range(i+1, min(i+5, len(lines))):
                    print(f"    Line {j+1}: {lines[j].strip()}")
