from pathlib import Path
p = Path("api_server.py")
text = p.read_text(encoding="utf-8")
lines = text.splitlines()
for i in range(1216, 1240):
    print(lines[i].encode('ascii', errors='replace').decode('ascii'))
