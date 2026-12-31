import subprocess
import hashlib
from pathlib import Path

out = subprocess.check_output(['git', 'status', '--short'], text=True)
lines = out.splitlines()
print(f"Total git status lines: {len(lines)}")

files_info = []
for line in lines:
    status = line[:2].strip()
    fname = line[3:].strip().strip('"')
    p = Path(fname)
    sha256 = 'N/A'
    size = 0
    if p.exists() and p.is_file():
        try:
            b = p.read_bytes()
            sha256 = hashlib.sha256(b).hexdigest()
            size = len(b)
        except Exception:
            pass
    files_info.append({
        'path': fname,
        'status': status,
        'sha256': sha256,
        'size': size
    })

db_files = [f for f in files_info if f['path'].startswith('database/')]
print(f"Database files in git status ({len(db_files)}):")
for f in db_files:
    print(f"  [{f['status']}] {f['path']}")

env_files = [f for f in files_info if '.env' in f['path']]
print(f"Env files in git status ({len(env_files)}):")
for f in env_files:
    print(f"  [{f['status']}] {f['path']}")

log_files = [f for f in files_info if f['path'].startswith('logs/') or '.pid' in f['path']]
print(f"Log/PID files in git status ({len(log_files)}):")
for f in log_files:
    print(f"  [{f['status']}] {f['path']}")

# Check whether disease_detector.db or disease_detector_preview.db are in git status
print("\nIs disease_detector.db in git status?", any('disease_detector.db' in f['path'] for f in files_info))
print("Is disease_detector_preview.db in git status?", any('disease_detector_preview.db' in f['path'] for f in files_info))
