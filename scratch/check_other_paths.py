import glob, re, os

all_html_js = glob.glob('frontend2/*.html') + glob.glob('frontend2/*.js') + glob.glob('frontend2/*.css')
other_paths = set()
for f in all_html_js:
    with open(f, 'r', encoding='utf-8', errors='ignore') as fp:
        c = fp.read()
    for m in re.findall(r'''(?:href|src|url)\s*[\(=][\'"](/[^'" >]+)[\'"]''', c):
        clean = m.split('?')[0].split('#')[0]
        if not clean.startswith('/frontend2') and not clean.startswith('/static/frontend2') and not clean.startswith('/api'):
            other_paths.add((clean, f))

print("=== OTHER PATHS REFERENCED ===")
for path, source_file in sorted(other_paths):
    exists = os.path.exists(path.lstrip('/'))
    exists_fe2 = os.path.exists(os.path.join('frontend2', path.lstrip('/')))
    print(f"{path:30} in {source_file:25} (root: {exists}, fe2: {exists_fe2})")
