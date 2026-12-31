import re
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

with open('frontend2/predict.html', 'r', encoding='utf-8') as f:
    text = f.read()

matches = [m.start() for m in re.finditer(r'Dịch vụ phân tích hiện không khả dụng', text)]
print('Matches found:', len(matches))
for i, pos in enumerate(matches):
    print(f'=== MATCH {i+1} ===')
    chunk = text[max(0, pos-300):min(len(text), pos+400)]
    for line in chunk.splitlines():
        print('  ', line)
