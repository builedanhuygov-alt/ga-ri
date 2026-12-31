import sys
sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
import re

text = Path("frontend2/calendar.html").read_text(encoding="utf-8")
script_blocks = re.findall(r'<script(?![^>]*src=)[^>]*>(.*?)</script>', text, re.DOTALL)
block1 = script_blocks[1]
lines = block1.split('\n')
for i, l in enumerate(lines[:120]):
    print(f"{i+1:3d}: {l}")
