with open('api_server.py', 'r', encoding='utf-8') as src:
    lines = src.readlines()

for i, line in enumerate(lines[:350]):
    if 'FRONTEND2_DIR /' in line:
        print(f"Line {i+1}: {line.strip()}")
