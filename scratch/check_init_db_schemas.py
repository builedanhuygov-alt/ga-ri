with open('gari_database.py', 'r', encoding='utf-8') as f:
    text = f.read()

import re
init_funcs = [line for line in text.splitlines() if 'def init_' in line or 'CREATE TABLE' in line]
print("gari_database init functions / tables:")
for l in init_funcs[:20]:
    print(" ", l.strip())

with open('init_db.py', 'r', encoding='utf-8') as f:
    text2 = f.read()
init_funcs2 = [line for line in text2.splitlines() if 'def ' in line or 'CREATE TABLE' in line]
print("init_db.py definitions:")
for l in init_funcs2[:20]:
    print(" ", l.strip())
