import glob, re, os

images = set()
for f in glob.glob('frontend2/*.html') + glob.glob('frontend2/*.js') + glob.glob('frontend2/*.css'):
    with open(f, 'r', encoding='utf-8', errors='ignore') as fp:
        c = fp.read()
    for m in re.findall(r'[\'\"\(]([^\'\"\)]+\.(?:jpg|jpeg|png|svg|webp|gif))[\'\"\)]', c):
        if not m.startswith('http'):
            images.add((m, f))

print("=== ALL IMAGE REFERENCES IN FRONTEND2 ===")
for img, src in sorted(images):
    clean = img.split('?')[0].split('#')[0]
    rel = clean.replace('/static/frontend2/', '').replace('/frontend2/', '')
    full_path = os.path.join('frontend2', rel)
    print(f"{clean:50} in {src:25} -> exists: {os.path.exists(full_path)} ({full_path})")
