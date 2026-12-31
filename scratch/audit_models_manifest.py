import os
import sys
import json
import hashlib
from pathlib import Path

MODELS_DIR = Path("models")
manifest = []

for item in sorted(MODELS_DIR.iterdir()):
    if item.is_dir() and not item.name.startswith("."):
        config_path = item / "config.json"
        weight_safetensors = item / "model.safetensors"
        weight_pt = item / "model.pt"
        weight_bin = item / "pytorch_model.bin"
        
        weight_file = None
        for w in [weight_safetensors, weight_pt, weight_bin]:
            if w.exists():
                weight_file = w
                break
                
        cfg = {}
        if config_path.exists():
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
            except Exception as e:
                cfg = {"error": str(e)}
                
        size_bytes = weight_file.stat().st_size if weight_file else 0
        size_mb = round(size_bytes / (1024 * 1024), 2)
        
        manifest.append({
            "name": item.name,
            "has_config": config_path.exists(),
            "weight_file": weight_file.name if weight_file else None,
            "size_mb": size_mb,
            "arch": cfg.get("arch", "unknown"),
            "num_classes": len(cfg.get("classes", [])) if "classes" in cfg else cfg.get("num_classes", 0),
            "framework": cfg.get("framework", "timm" if "arch" in cfg else "unknown"),
            "image_size": cfg.get("image_size", 224),
            "kind": cfg.get("kind", "crop_disease" if "classes" in cfg else "general")
        })

print(f"Total models/directories audited: {len(manifest)}")
total_mb = sum(m["size_mb"] for m in manifest)
print(f"Total weights size: {total_mb:.2f} MB (~{total_mb/1024:.2f} GB)")

with open("scratch/models_manifest_audit.json", "w", encoding="utf-8") as f:
    json.dump({"total_models": len(manifest), "total_size_mb": total_mb, "models": manifest}, f, indent=2, ensure_ascii=False)

print("\nSample top models:")
for m in manifest[:15]:
    print(f" - {m['name']}: {m['arch']} | {m['size_mb']} MB | {m['num_classes']} classes | {m['weight_file']}")

print("\n--- GENERAL & DETECTOR MODELS ---")
for m in manifest:
    if "tong" in m["name"].lower() or "detector" in m["name"].lower() or "crop" in m["name"].lower():
        print(f" • {m['name']}: arch={m['arch']}, size={m['size_mb']}MB, classes={m['num_classes']}, weight={m['weight_file']}")
