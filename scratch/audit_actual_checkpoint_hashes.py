import hashlib
import json
import csv
from pathlib import Path

models_dir = Path("models")

# Find all physical weight files
all_weight_files = []
for p in sorted(models_dir.glob("*")):
    if p.is_dir() and p.name not in ("Crop", "detectors"):
        for wf in ("model.safetensors", "best.pt"):
            if (p / wf).exists():
                all_weight_files.append(p / wf)

# Detectors subdirectories
for p in sorted(models_dir.glob("detectors/*")):
    if p.is_dir():
        for wf in ("model.safetensors", "best.pt"):
            if (p / wf).exists():
                all_weight_files.append(p / wf)

print(f"Total physical weight files found: {len(all_weight_files)}")

actual_manifest = []

for wf in all_weight_files:
    model_dir = wf.parent
    rel_path = model_dir.relative_to(models_dir).as_posix()
    
    # Compute SHA-256 directly
    h = hashlib.sha256()
    with open(wf, "rb") as f:
        while chunk := f.read(1048576):
            h.update(chunk)
    actual_hash = h.hexdigest()
    size_bytes = wf.stat().st_size
    size_mb = round(size_bytes / (1024.0 * 1024.0), 2)
    
    # Read config.json
    cfg_file = model_dir / "config.json"
    arch = "unknown"
    classes = []
    if cfg_file.exists():
        try:
            with open(cfg_file, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                arch = cfg.get("architectures", [cfg.get("model_type", "unknown")])[0]
                classes = cfg.get("classes", [])
                if not classes and "id2label" in cfg:
                    classes = list(cfg["id2label"].values())
        except Exception as e:
            arch = f"error: {e}"
    elif wf.name == "best.pt":
        arch = "YOLOv8"
        classes = ["leaf", "disease"]
        
    actual_manifest.append({
        "physical_dir": rel_path,
        "weight_file": wf.name,
        "size_bytes": size_bytes,
        "size_mb": size_mb,
        "actual_sha256": actual_hash,
        "architecture": arch,
        "num_classes": len(classes)
    })

print(f"Computed hashes for {len(actual_manifest)} physical models.")

# Write manifest JSON
with open("scratch/actual_checkpoint_manifest.json", "w", encoding="utf-8") as f:
    json.dump(actual_manifest, f, indent=2)

# Print all
for m in actual_manifest:
    print(f"{m['physical_dir']:25s} | {m['weight_file']:18s} | {m['size_mb']:6.2f} MB | {m['actual_sha256']}")
