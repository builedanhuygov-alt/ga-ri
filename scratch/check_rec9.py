with open('scratch/test_phase_3_5h_3_acceptance.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, l in enumerate(lines):
    if 'record(9,' in l:
        for j in range(max(0, i-10), min(len(lines), i+5)):
            print(lines[j], end='')
