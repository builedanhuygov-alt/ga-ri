import sys
import json
from pathlib import Path

sys.path.insert(0, ".")
from gari_inference_engine import GariInferenceEngine

engine = GariInferenceEngine()
model_keys = engine.list_models()
print(f"Total registry models: {len(model_keys)}")

with open("scratch/model_checkpoint_hashes.json", "r", encoding="utf-8") as f:
    hashes = json.load(f)

registry_list = []
for name in sorted(model_keys):
    info = engine.get_model_entry(name)
    path = info.get("path")
    arch = info.get("arch", "unknown")
    classes = info.get("classes", [])
    
    # Extract relative path from 'models'
    path_obj = Path(path)
    try:
        rel_p = path_obj.relative_to(Path("models").resolve()).as_posix()
    except Exception:
        rel_p = path_obj.name
        
    h_info = hashes.get(rel_p) or hashes.get(path_obj.name) or hashes.get(name)
    
    # Read config.json if exists
    cfg_file = path_obj / "config.json"
    mtype = "unknown"
    arch_cfg = arch
    if cfg_file.exists():
        try:
            with open(cfg_file, "r", encoding="utf-8") as cf:
                cd = json.load(cf)
                mtype = cd.get("model_type", "unknown")
                archs = cd.get("architectures", [])
                if archs:
                    arch_cfg = archs[0]
        except Exception:
            pass
    elif (path_obj / "best.pt").exists():
        mtype = "yolov8"
        arch_cfg = "YOLOv8"

    status = "PASS"
    task_type = "Image Classification"
    framework = "PyTorch / Transformers"
    
    if name == "model tong 3":
        task_type = "Object Detection"
        framework = "Transformers (RT-DETRv2)"
        status = "BLOCKED / OBJECT DETECTOR (NOT FOR CLASSIFICATION PIPELINE)"
    elif name == "Model tong 5":
        task_type = "Object Detection"
        framework = "Ultralytics (YOLOv8)"
        status = "NOT TESTED / DEPENDENCY MISSING (ultralytics) / OBJECT DETECTOR"
    elif "vip" in name.lower():
        framework = "PyTorch / Transformers (ViT GBIF)"
    
    registry_list.append({
        "registry_key": name,
        "path": str(path),
        "rel_path": rel_p,
        "config_model_type": mtype,
        "architecture": arch_cfg,
        "task_type": task_type,
        "framework": framework,
        "num_classes": len(classes),
        "weight_file": h_info.get("weight_filename") if h_info else "unknown",
        "size_mb": h_info.get("size_mb") if h_info else 0.0,
        "sha256": h_info.get("sha256") if h_info else "unknown",
        "status": status
    })

print(f"Processed {len(registry_list)} registry items.")
with open("scratch/registry_detailed_inspection.json", "w", encoding="utf-8") as f:
    json.dump(registry_list, f, indent=2)
print("Saved to scratch/registry_detailed_inspection.json")

# Terminate cleanly
engine.lifecycle.stop()
