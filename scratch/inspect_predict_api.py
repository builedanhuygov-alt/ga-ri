import sys

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

with open('api_server.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, l in enumerate(lines):
    if '@app.post("/api/plant/diagnose")' in l:
        print(f"Found at line {i+1}")
        for j in range(i, min(len(lines), i + 120)):
            print(f"{j+1}: {lines[j].rstrip()}")
        break
