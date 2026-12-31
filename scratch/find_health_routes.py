with open('api_server.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, l in enumerate(lines[:1000]):
    if 'def health' in l or 'def ready' in l or 'def live' in l:
        print(f"Line {i+1}: {l.strip()}")
        for j in range(max(0, i-3), min(len(lines), i+10)):
            print(f"  {lines[j].strip()}")
