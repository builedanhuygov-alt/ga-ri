import glob, re, os

print("=== ALL /static/frontend2/ REFERENCES IN FRONTEND2 ===")
all_matches = set()
for f in glob.glob('frontend2/*.html') + glob.glob('frontend2/*.js') + glob.glob('frontend2/*.css'):
    with open(f, 'r', encoding='utf-8', errors='ignore') as fp:
        c = fp.read()
    for m in re.findall(r'/static/frontend2/[a-zA-Z0-9_\-\./]+', c):
        all_matches.add(m)

for m in sorted(all_matches):
    rel_path = m.replace('/static/frontend2/', '')
    fe2_exists = os.path.exists(os.path.join('frontend2', rel_path))
    root_exists = os.path.exists(m.lstrip('/'))
    print(f"{m:45} -> fe2: {fe2_exists} | root: {root_exists}")
