with open('gari_database.py', 'r', encoding='utf-8') as f:
    text = f.read()

import re
matches = list(re.finditer(r'def save_diagnosis', text))
print('save_diagnosis occurrences:', len(matches))
for m in matches:
    idx = text[:m.start()].count('\n') + 1
    print(f'Line {idx}: {text.splitlines()[idx-1]}')

# Check what database file gari_database uses
matches_db = list(re.finditer(r'DB_PATH|database_path|sqlite3\.connect', text))
print('\nDatabase connections in gari_database.py:')
for m in matches_db[:10]:
    idx = text[:m.start()].count('\n') + 1
    print(f'Line {idx}: {text.splitlines()[idx-1].strip()[:80]}')
