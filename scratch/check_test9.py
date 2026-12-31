with open('scratch/test_phase_3_5h_3_acceptance.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, l in enumerate(lines):
    if 'Test 9:' in l or 'Test 10:' in l:
        for j in range(i, min(len(lines), i+15)):
            print(lines[j], end='')
