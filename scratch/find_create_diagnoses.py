with open('gari_database.py', 'r', encoding='utf-8') as f:
    text = f.read()

import re
match = re.search(r'CREATE TABLE IF NOT EXISTS diagnoses', text)
if match:
    idx = text[:match.start()].count('\n') + 1
    print(f'CREATE TABLE diagnoses is at line {idx}')
    lines = text.splitlines()[idx-1:idx+60]
    for l in lines:
        print(l)
