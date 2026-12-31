import subprocess
import hashlib
from pathlib import Path
import json

out = subprocess.check_output(['git', 'status', '--short'], text=True)
lines = out.splitlines()

classified = {
    '1_required_runtime_source': [],
    '2_required_configuration': [],
    '3_required_migration_schema': [],
    '4_test_files': [],
    '5_audit_scripts_reports': [],
    '6_local_only_artifacts': [],
    '7_sensitive_prohibited': []
}

# Explicit definition based on Phase 3.5H.7 and 3.5H.8
runtime_source = {
    'gari_db_config.py',
    'gari_database.py',
    'gari_idempotency.py',
    'gari_quota.py',
    'gari_b2b.py',
    'gari_billing_adapter.py',
    'gari_config.py',
    'gari_entitlements.py',
    'gari_firebase.py',
    'gari_payment.py',
    'gari_plans.py',
    'gari_privacy.py',
    'gari_revenue.py',
    'gari_vouchers.py',
    'api_server.py',
    'api/[...path].js',
    'frontend2/api/[...path].js',
    'frontend2/index.html'
}

scripts_preview = {
    'scripts/init_preview_db.py',
    'scripts/run_ai_worker_preview.py'
}

for line in lines:
    st = line[:2].strip()
    p_str = line[3:].strip().strip('"')
    p = Path(p_str)
    
    # Check sensitive / prohibited first
    if p_str.startswith('logs/') or '.pid' in p_str or 'tunnel_url' in p_str:
        classified['7_sensitive_prohibited'].append((p_str, st, 'Runtime process state / log'))
    elif '.env' in p_str or p_str.endswith('.key') or p_str.endswith('.pem'):
        classified['7_sensitive_prohibited'].append((p_str, st, 'Potential secret / env'))
    elif 'disease_detector.db' in p_str:
        classified['7_sensitive_prohibited'].append((p_str, st, 'Production database or DB backup snapshot'))
    elif p_str.endswith('.backup_pre_3_5h_7') or p_str.endswith('.backup_pre_3_5h_3') or p_str.endswith('.backup_pre_3_5h_3_2'):
        classified['6_local_only_artifacts'].append((p_str, st, 'Local forensic backup snapshot'))
    elif p_str in runtime_source:
        classified['1_required_runtime_source'].append((p_str, st, 'Core runtime code'))
    elif p_str in scripts_preview:
        classified['2_required_configuration'].append((p_str, st, 'Preview runner / DB bootstrap configuration'))
    elif p_str.startswith('tests/') or 'test_' in p_str:
        classified['4_test_files'].append((p_str, st, 'Test suite file'))
    elif p_str.startswith('scratch/') or p_str.startswith('tools/'):
        classified['5_audit_scripts_reports'].append((p_str, st, 'Audit scratch script / tool'))
    else:
        classified['6_local_only_artifacts'].append((p_str, st, 'Uncategorized working tree artifact'))

print("CLASSIFICATION SUMMARY:")
for cat, items in classified.items():
    print(f"  {cat}: {len(items)} items")

with open('scratch/commit_scope_classified.json', 'w', encoding='utf-8') as f:
    json.dump(classified, f, indent=2)
