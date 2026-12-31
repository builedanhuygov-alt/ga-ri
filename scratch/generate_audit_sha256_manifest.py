import hashlib
import csv
from pathlib import Path

audit_dir = Path("GARI_FINAL_ACCEPTANCE_AUDIT")
manifest_file = audit_dir / "GARI_FINAL_AUDIT_SHA256_MANIFEST.csv"

rows = []

for p in sorted(audit_dir.rglob("*")):
    if p.is_file() and p.name != "GARI_FINAL_AUDIT_SHA256_MANIFEST.csv":
        size_bytes = p.stat().st_size
        h = hashlib.sha256()
        with open(p, "rb") as f:
            while chunk := f.read(1024 * 1024):
                h.update(chunk)
        sha256_hex = h.hexdigest()
        rel_path = str(p.relative_to(audit_dir)).replace("\\", "/")
        rows.append({
            "relative_path": rel_path,
            "filename": p.name,
            "size_bytes": size_bytes,
            "sha256": sha256_hex
        })

fieldnames = ["relative_path", "filename", "size_bytes", "sha256"]

with open(manifest_file, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)

print(f"Generated manifest with {len(rows)} entries at {manifest_file}")
