from pathlib import Path
p = Path("frontend2/app.js")
text = p.read_text(encoding="utf-8")
for i, line in enumerate(text.splitlines()):
    if "isPublicPage" in line:
        print(f"Line {i+1}: {line}")
