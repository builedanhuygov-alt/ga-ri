from pathlib import Path
p = Path("frontend2/calendar.html")
text = p.read_text(encoding="utf-8")
for i, line in enumerate(text.splitlines()[440:480]):
    print(line.encode('ascii', errors='replace').decode('ascii'))
