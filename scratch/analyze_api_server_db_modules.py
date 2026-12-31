import sys, os
from pathlib import Path

# Analyze imported modules from api_server
with open('api_server.py', 'r', encoding='utf-8') as f:
    text = f.read()

import ast
tree = ast.parse(text)
imported_modules = set()
for node in ast.walk(tree):
    if isinstance(node, ast.Import):
        for alias in node.names:
            imported_modules.add(alias.name)
    elif isinstance(node, ast.ImportFrom):
        if node.module:
            imported_modules.add(node.module)

local_imports = sorted([m for m in imported_modules if os.path.exists(f"{m}.py") or os.path.exists(m.replace('.', '/') + '.py')])
print("Local imported modules by api_server.py:", len(local_imports))
print(local_imports)

# Check each module for DB connection / path definition
db_using_modules = []
for m in local_imports:
    file_path = f"{m}.py" if os.path.exists(f"{m}.py") else m.replace('.', '/') + '.py'
    with open(file_path, 'r', encoding='utf-8', errors='ignore') as fp:
        content = fp.read()
        patterns = []
        if 'sqlite3.connect' in content: patterns.append('connect')
        if 'DB_PATH' in content: patterns.append('DB_PATH')
        if 'DATABASE_PATH' in content: patterns.append('DATABASE_PATH')
        if 'disease_detector.db' in content: patterns.append('hardcoded_db')
        if patterns:
            db_using_modules.append((m, patterns))

print("\nModules with database references:", len(db_using_modules))
for m, pats in db_using_modules:
    print(f" - {m}: {pats}")
