from pathlib import Path
p = Path("scratch/test_quota_frontend_playwright.py")
text = p.read_text(encoding="utf-8")
for line in text.splitlines()[40:90]:
    print(line)
