import shutil, os

modules = [
    'gari_config.py', 'gari_database.py', 'gari_quota.py', 'gari_idempotency.py',
    'gari_b2b.py', 'gari_billing_adapter.py', 'gari_entitlements.py',
    'gari_firebase.py', 'gari_payment.py', 'gari_plans.py',
    'gari_privacy.py', 'gari_revenue.py', 'gari_vouchers.py'
]

for m in modules:
    dst = f"{m}.backup_pre_3_5h_7"
    if not os.path.exists(dst):
        shutil.copy2(m, dst)
        print(f"Backed up {m} -> {dst}")
    else:
        print(f"Backup already exists: {dst}")

print("Pre-modification backups complete.")
