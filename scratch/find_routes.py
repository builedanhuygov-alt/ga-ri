import re

with open("api_server.py", encoding="utf-8") as f:
    text = f.read()

routes = []
for i, line in enumerate(text.splitlines(), 1):
    m = re.search(r'@app\.(get|post|put|delete|patch|options)\(\s*[\'"]([^\'"]+)', line)
    if m:
        routes.append((i, m.group(1).upper(), m.group(2)))

print(f"Total FastAPI routes in api_server.py: {len(routes)}")
for r in routes:
    if any(k in r[2] for k in ["predict", "diagnose", "plant"]):
        print(f"Line {r[0]:4d}: {r[1]:6s} {r[2]}")
