import glob, re

for f in sorted(glob.glob('frontend2/*.html')):
    with open(f, 'r', encoding='utf-8', errors='ignore') as fp:
        c = fp.read()
    styles = re.findall(r'<link[^>]*rel=[\'"]stylesheet[\'"][^>]*>', c)
    scripts = re.findall(r'<script[^>]*src=[\'"][^\'"]+[\'"][^>]*>', c)
    print(f"=== {f} ===")
    for s in styles:
        print(f"  STYLE: {s.strip()}")
    for sc in scripts:
        print(f"  SCRIPT: {sc.strip()}")
