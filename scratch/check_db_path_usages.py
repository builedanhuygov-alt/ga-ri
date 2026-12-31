modules = [
    'gari_b2b.py', 'gari_billing_adapter.py', 'gari_entitlements.py',
    'gari_firebase.py', 'gari_payment.py', 'gari_plans.py',
    'gari_privacy.py', 'gari_revenue.py', 'gari_vouchers.py'
]

for m in modules:
    print(f"=== {m} ===")
    with open(m, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    for i, line in enumerate(lines):
        if 'DB_PATH' in line:
            print(f"  Line {i+1}: {line.strip()}")
