import os, sys

sys.stdout.reconfigure(encoding='utf-8')

targets = [
    'api/[...path].js',
    'frontend2/api/[...path].js',
    'frontend2/index.html',
    'frontend2/predict.html',
    'scratch/gari_ai_bridge_worker.js',
    'api_server.py',
    'gari_quota.py',
    'gari_auth.py',
    'gari_plans.py',
    'gari_database.py'
]

keywords = ['x-client-id', 'client_override', 'guest_', 'x-forwarded-for', 'cf-connecting-ip']

for target in targets:
    if not os.path.exists(target):
        continue
    with open(target, 'r', encoding='utf-8', errors='ignore') as fp:
        for lno, line in enumerate(fp, 1):
            line_lower = line.lower()
            for kw in keywords:
                if kw in line_lower:
                    print(f"{target}:{lno} [{kw}] -> {line.strip()[:100]}")
                    break
