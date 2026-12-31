with open('scratch/test_phase_3_5h_3_acceptance.py', 'r', encoding='utf-8') as f:
    text = f.read()

import re
matches = list(re.finditer(r'firebase-client', text))
print('firebase-client in test_phase_3_5h_3_acceptance.py:', len(matches))
for m in matches:
    idx = text[:m.start()].count('\n') + 1
    print(f'Line {idx}: {text.splitlines()[idx-1]}')
