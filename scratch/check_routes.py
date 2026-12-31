import re

with open('api_server.py', 'r', encoding='utf-8') as f:
    text = f.read()

matches = list(re.finditer(r'@app\.(get|post|put|delete|patch)\([\'"]([^\'"]+)', text))
print(f'Total endpoints found: {len(matches)}')

routes_by_path = {}
for m in matches:
    method = m.group(1).upper()
    path = m.group(2)
    routes_by_path.setdefault(path, []).append(method)

for path in ['/predict', '/api/predict', '/login', '/history', '/dashboard', '/docs', '/uploads']:
    print(f"{path}: {routes_by_path.get(path, 'NOT FOUND')}")

# Check any path that starts with /uploads
upload_routes = {p: m for p, m in routes_by_path.items() if 'upload' in p}
print(f"Upload routes: {upload_routes}")
