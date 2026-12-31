import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

excluded_dirs = {
    '.git', '.venv', 'node_modules', '__pycache__', '.pytest_cache', 
    'build', 'dist', '.system_generated', 'data', 'models', 
    'training_data', 'uploads', 'logs', '_archive', 'assets', 'images', 'mobile'
}
excluded_exts = {'.onnx', '.pt', '.pth', '.bin', '.db', '.png', '.jpg', '.jpeg', '.gif', '.ico', '.svg', '.woff', '.woff2', '.ttf', '.eot', '.pyc', '.zip', '.tar', '.gz'}

keywords = [
    'x-client-id',
    'x-forwarded-for',
    'x-real-ip',
    'client_override',
    'get_client_identifier',
    'x-gari-trusted',
    'cf-connecting-ip',
    'x-vercel-forwarded-for'
]

results = {kw: [] for kw in keywords}
scanned_files_count = 0

for root, dirs, files in os.walk('.'):
    # Filter dirs in place
    dirs[:] = [d for d in dirs if d not in excluded_dirs and not d.startswith('.')]
    
    for f in files:
        ext = os.path.splitext(f)[1].lower()
        if ext in excluded_exts:
            continue
        filepath = os.path.join(root, f)
        scanned_files_count += 1
        
        try:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as fp:
                for lno, line in enumerate(fp, 1):
                    line_lower = line.lower()
                    for kw in keywords:
                        if kw in line_lower:
                            results[kw].append({
                                'file': filepath.replace('\\', '/'),
                                'line': lno,
                                'text': line.strip()[:140]
                            })
        except Exception:
            pass

print(f"Total files scanned: {scanned_files_count}")
for kw, matches in results.items():
    print(f"\n=== KEYWORD: '{kw}' ({len(matches)} occurrences) ===")
    for m in matches:
        print(f"  {m['file']}:{m['line']} -> {m['text']}")
