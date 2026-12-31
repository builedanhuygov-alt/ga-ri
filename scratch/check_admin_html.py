import sys
sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
import re

text = Path("frontend2/admin.html").read_text(encoding="utf-8")
scripts = re.findall(r'<script[^>]*src=["\']([^"\']+)["\']', text)
print("Scripts in admin.html:", scripts)
inline_modules = re.findall(r'<script\s+type="module"[^>]*>(.*?)</script>', text, re.DOTALL)
print(f"Inline module count: {len(inline_modules)}")
if inline_modules:
    for line in inline_modules[0].splitlines()[:25]:
        print("  ", line)
