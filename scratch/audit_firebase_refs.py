import os

ROOT = os.getcwd()
EXCLUDE_DIRS = {'.git', '.venv', 'node_modules', 'models', '__pycache__', '.pytest_cache', '.vercel', 'database'}

findings = []

for root, dirs, files in os.walk(ROOT):
    dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
    for file in files:
        if file.endswith(('.py', '.html', '.js')):
            path = os.path.join(root, file)
            rel_path = os.path.relpath(path, ROOT)
            try:
                with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                    for line_num, line in enumerate(f, 1):
                        if 'firebase-client.js' in line:
                            findings.append((rel_path, line_num, line.strip()))
            except Exception:
                pass

print(f"Total references found: {len(findings)}")
for rel_path, line_num, line in findings:
    print(f"{rel_path}:{line_num}: {line}")
