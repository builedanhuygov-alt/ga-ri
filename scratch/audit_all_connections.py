import os, re

root_dir = "."
excluded = ['.git', 'node_modules', '.venv', '__pycache__', '_archive']

findings = []

for r, dirs, files in os.walk(root_dir):
    if any(ex in r for ex in excluded):
        continue
    for f in files:
        if f.endswith('.py'):
            p = os.path.join(r, f)
            try:
                with open(p, 'r', encoding='utf-8', errors='ignore') as fp:
                    for i, line in enumerate(fp):
                        if any(pattern in line for pattern in [
                            'sqlite3.connect', 'DB_PATH', 'DEFAULT_DB_PATH', 
                            'DATABASE_PATH', 'disease_detector.db', 'get_connection', 
                            'get_db_connection'
                        ]):
                            findings.append((p, i + 1, line.strip()))
            except Exception as e:
                pass

print(f"Total matching lines: {len(findings)}")
with open('scratch/all_sqlite_connections_audit.txt', 'w', encoding='utf-8') as out:
    for p, l, text in findings:
        out.write(f"{p}:{l} | {text}\n")
print("Saved to scratch/all_sqlite_connections_audit.txt")
