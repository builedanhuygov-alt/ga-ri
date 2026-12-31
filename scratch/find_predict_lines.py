with open('api_server.py', 'r', encoding='utf-8') as src:
    lines = src.readlines()

for i, line in enumerate(lines):
    if '/predict' in line and ('@app' in line or 'include_router' in line or 'add_api_route' in line):
        print(f"Line {i+1}: {line.strip()}")
