import os
for f in os.listdir('.'):
    if f.endswith('.py'):
        with open(f, 'r', encoding='utf-8', errors='ignore') as fp:
            c = fp.read()
            if 'sqlite3.connect' in c or 'disease_detector.db' in c:
                # check if not in the 13
                m = f[:-3]
                print(f"{f}: {'connect' if 'sqlite3.connect' in c else ''} {'hardcoded_db' if 'disease_detector.db' in c else ''}")
