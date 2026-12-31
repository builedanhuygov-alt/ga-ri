import sys
import json
import csv
from pathlib import Path

sys.path.insert(0, ".")
from gari_inference_engine import GariInferenceEngine

engine = GariInferenceEngine()
models = engine.list_models()

with open("scratch/model_checkpoint_hashes.json", "r", encoding="utf-8") as f:
    hashes = json.load(f)

# Sort models by crop_id
models = sorted(models, key=lambda x: x["crop_id"])

fieldnames = [
    "registry_key",
    "physical_path",
    "architecture",
    "framework",
    "task_type",
    "num_classes",
    "weight_file",
    "weight_size_mb",
    "sha256_hash",
    "gradcam_supported",
    "status",
    "reconciliation_notes"
]

rows = []

for m in models:
    cid = m["crop_id"]
    arch = m.get("arch", "unknown")
    fw = m.get("framework", "timm")
    kind = m.get("kind", "disease")
    n_classes = m.get("classes_count", 0)
    w_file = m.get("weight_file", "model.safetensors")
    w_size = m.get("weight_size_mb", 0.0)
    
    # Map physical path
    phys_dir = "models/" + cid
    if cid in ("Model tong 2", "Model tong 2 (vip)"):
        phys_dir = "models/Model tong 2 (vip)"
    elif cid in ("model tong 4", "model tong 4 (vip)"):
        phys_dir = "models/model tong 4 (vip)"
    
    # Lookup hash
    h_info = hashes.get(cid)
    if not h_info:
        # Check alias or dir name
        if cid == "Model tong 2":
            h_info = hashes.get("Model tong 2 (vip)")
        elif cid == "model tong 4":
            h_info = hashes.get("model tong 4 (vip)")
        elif cid == "model tong 3":
            h_info = hashes.get("model tong 3")
        elif cid == "Model tong 5":
            h_info = hashes.get("Model tong 5")
            
    sha256 = h_info["sha256"] if h_info else "UNKNOWN"
    if h_info:
        w_size = h_info["size_mb"]
        w_file = h_info["weight_filename"]

    # Classify task type and status
    task_type = "Image Classification"
    status = "PASS"
    gradcam = True
    notes = "Standard crop disease classification"
    
    if cid == "model tong 3":
        task_type = "Object Detection"
        fw = "transformers (RT-DETRv2)"
        arch = "RTDetrV2ForObjectDetection"
        status = "BLOCKED / OBJECT DETECTOR (NOT FOR CLASSIFICATION PIPELINE)"
        gradcam = False
        notes = "Physical asset intact (model.safetensors, 76.90MB). Fails AutoModelForImageClassification loader because it is RT-DETRv2 object detector."
    elif cid == "Model tong 5":
        task_type = "Object Detection"
        fw = "ultralytics (YOLOv8)"
        arch = "YOLOv8"
        status = "NOT TESTED / DEPENDENCY MISSING (ultralytics) / OBJECT DETECTOR"
        gradcam = False
        notes = "Physical asset intact (best.pt, 21.48MB). Requires ultralytics package (missing in .venv). Object detector."
    elif "vip" in cid.lower() or cid in ("Model tong 2", "model tong 4"):
        task_type = "Universal Taxonomy / Crop Classifier"
        if "2" in cid:
            arch = "vit_base_patch16_224 (GBIF)"
            notes = "Universal 14,829 plant species classifier (GBIF). Physical directory shared with alias."
        elif "4" in cid:
            arch = "convnext_small (Crop Identifier)"
            notes = "Top-level crop identifier (44 crops). Physical directory shared with alias."
    elif cid == "Model tong":
        task_type = "PlantVillage Universal Classifier"
        arch = "vit_base_patch16_224 (PlantVillage 38-class)"
        notes = "Baseline multi-crop PlantVillage model (38 classes, 327.43MB)."
    elif cid == "Tomato":
        notes = "Primary benchmark crop (10 disease classes)."

    rows.append({
        "registry_key": cid,
        "physical_path": phys_dir,
        "architecture": arch,
        "framework": fw,
        "task_type": task_type,
        "num_classes": n_classes,
        "weight_file": w_file,
        "weight_size_mb": w_size,
        "sha256_hash": sha256,
        "gradcam_supported": "YES" if gradcam else "NO",
        "status": status,
        "reconciliation_notes": notes
    })

csv_file = "GARI_MODEL_INVENTORY_FINAL.csv"
with open(csv_file, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)

print(f"Successfully generated {csv_file} with {len(rows)} entries.")

# Summary counts
pass_count = sum(1 for r in rows if r["status"] == "PASS")
blocked_count = sum(1 for r in rows if "BLOCKED" in r["status"])
not_tested_count = sum(1 for r in rows if "NOT TESTED" in r["status"])
unique_paths = len(set(r["physical_path"] for r in rows))
print(f"Summary: PASS={pass_count}, BLOCKED={blocked_count}, NOT_TESTED={not_tested_count}")
print(f"Unique physical directories: {unique_paths}")
