import sys
sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path

text = Path("auth-server/app/routes/admin.py").read_text(encoding="utf-8")
lines = text.splitlines()
for i in range(min(50, len(lines))):
    print(lines[i])
