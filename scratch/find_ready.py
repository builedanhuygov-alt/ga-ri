with open('api_server.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, l in enumerate(lines[:1000]):
    if '/ready' in l and '@app' in l:
        print(f"Line {i+1}: {l.strip()}")
        for j in range(i, min(len(lines), i+10)):
            print(f"  {lines[j].strip()}")
