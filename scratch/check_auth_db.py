with open('gari_auth.py', 'r', encoding='utf-8') as f:
    text = f.read()
import re
print("gari_auth db references:")
for line in text.splitlines():
    if any(k in line for k in ['db', 'database', 'sqlite', 'connect', 'user']):
        if 'def ' in line or 'import' in line or 'DB' in line or 'connect' in line:
            print("  ", line.strip())
