import sys
sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path

text = Path("frontend2/calendar.html").read_text(encoding="utf-8")
lines = text.split('\n')
for i in range(350, 480):
    if i < len(lines):
        print(f"{i+1:3d}: {lines[i]}")
