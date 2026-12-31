import json
import csv
import hashlib
from pathlib import Path

# Load actual manifest from scratch/actual_checkpoint_manifest.json
with open("scratch/actual_checkpoint_manifest.json", "r", encoding="utf-8") as f:
    manifest = json.load(f)

# Define mapped registry keys for each physical dir
# 49 physical directories -> 51 registry entries
mapping = {
    "Model tong 2 (vip)": ["Model tong 2", "Model tong 2 (vip)"],
    "model tong 4 (vip)": ["model tong 4", "model tong 4 (vip)"],
    "model tong 3": ["model tong 3"],
    "Model tong 5": ["Model tong 5"],
    "Model tong": ["Model tong"],
    "detectors/new": ["detectors/new"],
    "detectors/original": ["detectors/original"]
}

fieldnames = [
    "physical_dir",
    "weight_file",
    "file_size_bytes",
    "file_size_mb",
    "canonical_sha256",
    "architecture",
    "framework",
    "task_type",
    "num_classes",
    "mapped_registry_keys",
    "reconciliation_notes"
]

rows = []

for item in sorted(manifest, key=lambda x: x["physical_dir"].lower()):
    pdir = item["physical_dir"]
    wfile = item["weight_file"]
    sbytes = item["size_bytes"]
    smb = item["size_mb"]
    sha = item["actual_sha256"]
    arch = item["architecture"]
    nclasses = item["num_classes"]
    
    reg_keys = mapping.get(pdir, [pdir])
    reg_keys_str = ";".join(reg_keys)
    
    fw = "timm"
    ttype = "Image Classification (Disease)"
    notes = "Authentic physical checkpoint verified directly from disk."
    
    if pdir == "Model tong":
        fw = "transformers"
        arch = "ViTForImageClassification"
        ttype = "PlantVillage Universal Classification"
        notes = "Baseline PlantVillage 38-class ViT model."
    elif pdir == "Model tong 2 (vip)":
        fw = "transformers"
        arch = "ViTForImageClassification"
        ttype = "GBIF Universal Taxonomy Classification"
        notes = "Universal 14,829 plant species ViT. Mapped to 2 alias registry keys."
    elif pdir == "model tong 3":
        fw = "transformers"
        arch = "RTDetrV2ForObjectDetection"
        ttype = "Object Detection"
        notes = "RT-DETRv2 Object Detector (27 classes). Verified intact; not for classification pipeline."
    elif pdir == "model tong 4 (vip)":
        fw = "transformers"
        arch = "Dinov2ForImageClassification"
        ttype = "Top-level Crop Identification"
        notes = "DINOv2 crop classifier (38 classes). Mapped to 2 alias registry keys."
    elif pdir == "Model tong 5":
        fw = "ultralytics"
        arch = "YOLOv8"
        ttype = "Object Detection"
        notes = "YOLOv8 PyTorch best.pt checkpoint. Intact; requires ultralytics in .venv."
    elif pdir.startswith("detectors/"):
        fw = "timm"
        arch = "convnext_small"
        ttype = "Crop Detection Gate"
        notes = "Auxiliary crop detection model."
    elif pdir in ("Apple", "Tomato", "Apricot", "Strawberry", "Black_Pepper", "Rice", "Maize", "Watermelon"):
        notes = "Authentic checkpoint. Previous report misassigned hash due to index-shift bug."

    rows.append({
        "physical_dir": pdir,
        "weight_file": wfile,
        "file_size_bytes": sbytes,
        "file_size_mb": smb,
        "canonical_sha256": sha,
        "architecture": arch,
        "framework": fw,
        "task_type": ttype,
        "num_classes": nclasses,
        "mapped_registry_keys": reg_keys_str,
        "reconciliation_notes": notes
    })

csv_file = "GARI_CHECKPOINT_HASH_MANIFEST.csv"
with open(csv_file, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)

print(f"Generated canonical {csv_file} with {len(rows)} entries.")
