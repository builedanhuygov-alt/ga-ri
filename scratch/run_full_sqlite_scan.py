import os
import sys
import re
import json
from pathlib import Path

root = Path('.')
exclude_dirs = {'.venv', 'venv', 'node_modules', '.git', '__pycache__', '.pytest_cache', 'brain', 'antigravity'}

patterns = {
    'sqlite3.connect': re.compile(r'sqlite3\.connect\s*\('),
    'sqlite3.Connection': re.compile(r'sqlite3\.Connection'),
    'create_engine_sqlite': re.compile(r'create_engine\s*\(\s*[\'\"]sqlite'),
    'get_connection': re.compile(r'(?:gari_db_config\.)?get_connection\s*\('),
    'connect_sqlite': re.compile(r'connect\s*\([^)]*disease_detector'),
}

scanned_files = 0
matches = []

all_py_files = []
for p in root.rglob('*.py'):
    parts = set(p.parts)
    if parts & exclude_dirs:
        continue
    all_py_files.append(p)

all_py_files.sort()
scanned_files = len(all_py_files)

for p in all_py_files:
    try:
        content = p.read_text(encoding='utf-8', errors='ignore')
        for i, line in enumerate(content.splitlines(), 1):
            for pat_name, pat in patterns.items():
                if pat.search(line):
                    matches.append({
                        'file': str(p.as_posix()),
                        'line': i,
                        'pattern': pat_name,
                        'text': line.strip()
                    })
                    break
    except Exception as e:
        print(f"Error reading {p}: {e}")

print(f"SCANNED_PYTHON_FILES: {scanned_files}")
print(f"TOTAL_MATCHES: {len(matches)}")

# Category breakdown
categories = {
    'runtime_core': [],
    'runtime_service': [],
    'tests': [],
    'scripts_offline': [],
    'other': []
}

core_files = {'api_server.py', 'gari_database.py', 'gari_quota.py', 'gari_idempotency.py', 'gari_b2b.py', 'gari_auth.py', 'gari_db_config.py'}

for m in matches:
    f = m['file']
    if 'test' in f:
        categories['tests'].append(m)
    elif f.startswith('scripts/'):
        categories['scripts_offline'].append(m)
    elif f in core_files:
        categories['runtime_core'].append(m)
    elif f.startswith('gari_') or f.startswith('services/'):
        categories['runtime_service'].append(m)
    else:
        categories['other'].append(m)

summary = {cat: len(items) for cat, items in categories.items()}
print("CATEGORY_SUMMARY:", json.dumps(summary, indent=2))

out_dir = Path("scratch")
out_dir.mkdir(exist_ok=True)
with open(out_dir / "sqlite_scan_complete.json", "w", encoding="utf-8") as f:
    json.dump({
        "scanned_files_count": scanned_files,
        "total_matches_count": len(matches),
        "category_summary": summary,
        "categories": categories
    }, f, indent=2)

print("Scan complete. Saved to scratch/sqlite_scan_complete.json")
