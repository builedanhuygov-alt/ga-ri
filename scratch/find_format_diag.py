with open('gari_database.py', 'r', encoding='utf-8') as f:
    text = f.read()

import re
match = re.search(r'def _format_diagnosis_row', text)
if match:
    idx = text[:match.start()].count('\n') + 1
    print(f'_format_diagnosis_row is at line {idx}')
    lines = text.splitlines()[idx-1:idx+35]
    for l in lines:
        print(l)
