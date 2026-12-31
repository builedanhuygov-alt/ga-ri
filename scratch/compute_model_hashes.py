import hashlib
import json
from pathlib import Path

models_dir = Path("models")
hashes = {}

# Also include detectors/original and detectors/new
paths = sorted(list(models_dir.glob("*")) + list(models_dir.glob("detectors/*")))

for p in paths:
    if p.is_dir() and p.name not in ("Crop", "detectors"):
        rel_name = p.relative_to(models_dir).as_posix()
        weight_file = p / "model.safetensors"
        if not weight_file.exists():
            weight_file = p / "best.pt"
        if weight_file.exists():
            h = hashlib.sha256()
            with open(weight_file, "rb") as f:
                while chunk := f.read(1048576):
                    h.update(chunk)
            hashes[rel_name] = {
                "rel_path": rel_name,
                "weight_filename": weight_file.name,
                "size_bytes": weight_file.stat().st_size,
                "size_mb": round(weight_file.stat().st_size / (1024.0 * 1024.0), 2),
                "sha256": h.hexdigest()
            }

out_path = Path("scratch/model_checkpoint_hashes.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(hashes, f, indent=2)

print(f"Successfully computed hashes for {len(hashes)} model weight checkpoints.")
for k in sorted(hashes.keys())[:10]:
    v = hashes[k]
    print(f"  {k:25s}: {v['size_mb']:6.2f} MB | SHA-256: {v['sha256']}")
