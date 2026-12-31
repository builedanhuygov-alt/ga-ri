import sys
sys.path.insert(0, ".")
import os
import csv
import json
import hashlib
from pathlib import Path
from gari_inference_engine import GariInferenceEngine

manifest_path = Path("GARI_CHECKPOINT_HASH_MANIFEST.csv")
if not manifest_path.exists():
    print(f"Error: {manifest_path} does not exist!")
    sys.exit(1)

with open(manifest_path, "r", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    manifest_rows = list(reader)

engine = GariInferenceEngine()

verified_results = []
all_matched = True

for row in manifest_rows:
    crop_dir = row["physical_dir"]
    weight_file = row["weight_file"]
    expected_sha256 = row["canonical_sha256"]
    expected_size = int(row["file_size_bytes"])
    
    physical_path = Path("models") / crop_dir / weight_file
    if not physical_path.exists():
        print(f"FAILED: File not found: {physical_path}")
        all_matched = False
        status = "FILE_MISSING"
        actual_sha256 = "NONE"
        actual_size = 0
    else:
        actual_size = physical_path.stat().st_size
        h = hashlib.sha256()
        with open(physical_path, "rb") as f:
            while chunk := f.read(1024 * 1024):
                h.update(chunk)
        actual_sha256 = h.hexdigest()
        
        sha_match = (actual_sha256.lower() == expected_sha256.lower())
        size_match = (actual_size == expected_size)
        if sha_match and size_match:
            status = "MATCH_VERIFIED"
        else:
            status = "MISMATCH"
            all_matched = False
            print(f"MISMATCH in {crop_dir}: expected {expected_sha256}, got {actual_sha256}")
            
    # Check registry and alias
    registry_entry = engine.registry.get(crop_dir)
    from gari_inference_engine import ALIAS_MAP
    alias_matches = [alias for alias, target in ALIAS_MAP.items() if target == crop_dir]
    
    verified_results.append({
        "physical_dir": crop_dir,
        "weight_file": weight_file,
        "physical_path": str(physical_path),
        "manifest_sha256": expected_sha256,
        "actual_sha256": actual_sha256,
        "manifest_size_bytes": expected_size,
        "actual_size_bytes": actual_size,
        "status": status,
        "registered_in_engine": registry_entry is not None,
        "arch": registry_entry.arch if registry_entry else "UNKNOWN",
        "num_classes": len(registry_entry.classes) if registry_entry else 0,
        "aliases": alias_matches
    })

# Check detector models
detector_results = []
yolo_path = Path("models/yolov8_leaf_detector.pt")
if yolo_path.exists():
    h_yolo = hashlib.sha256()
    with open(yolo_path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h_yolo.update(chunk)
    detector_results.append({
        "name": "YOLOv8 Leaf Detector",
        "path": str(yolo_path),
        "size_bytes": yolo_path.stat().st_size,
        "sha256": h_yolo.hexdigest(),
        "status": "VALID_STANDALONE_DETECTOR"
    })
else:
    detector_results.append({
        "name": "YOLOv8 Leaf Detector",
        "path": str(yolo_path),
        "status": "NOT_FOUND"
    })

rtdetr_dir = Path("models/Crop")
if rtdetr_dir.exists():
    detector_results.append({
        "name": "RT-DETRv2 (Hugging Face)",
        "path": str(rtdetr_dir),
        "status": "UNCONFIGURED_STANDBY",
        "notes": "Custom HF configuration class 'RTDetrV2Config' not registered in standard transformers pipeline. Excluded from classification engine safely."
    })

evidence_json = {
    "total_classification_checkpoints_checked": len(manifest_rows),
    "all_hashes_matched": all_matched,
    "detectors": detector_results,
    "checkpoints": verified_results
}

out_path = Path("GARI_FINAL_ACCEPTANCE_AUDIT/evidence/checkpoint_integrity_verified.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(evidence_json, f, indent=2)

print(f"Checkpoint integrity audit complete. Matched: {all_matched}. Checked: {len(manifest_rows)}. Saved to {out_path}")
engine.unload_all()
