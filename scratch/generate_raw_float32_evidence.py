import sys
sys.path.insert(0, ".")
import csv
import json
import hashlib
import numpy as np
import torch
import torchvision.transforms as T
from PIL import Image
from pathlib import Path
from gari_inference_engine import GariInferenceEngine

# Create binary directory
npy_dir = Path("GARI_RAW_NPY")
npy_dir.mkdir(exist_ok=True)

# Load manifest for checkpoint hashes
with open("scratch/actual_checkpoint_manifest.json", "r", encoding="utf-8") as f:
    manifest_list = json.load(f)
checkpoint_hashes = {item["physical_dir"]: item["actual_sha256"] for item in manifest_list}

engine = GariInferenceEngine()

fixtures = [
    {
        "fixture_name": "tests/fixtures/test_leaf.jpg",
        "fixture_sha256": "139a8f22b737c029d06ada773a03359f9976831feb7fd66e9e39b59f41f331f7",
        "description": "Synthetic unit test green leaf fixture (6,109 bytes)"
    },
    {
        "fixture_name": "test_leaf.jpg",
        "fixture_sha256": "3320c46706d434c028aa93fde868140c48604a328844f2b1c553d020bdc9db06",
        "description": "Root test leaf image with real necrotic spots (11,797 bytes)"
    }
]

crops = ["Tomato", "Coffee", "Black_Pepper", "Rice", "Maize"]
source_commit = "e3e704332196118916117738e17e45e50d05fe60"
python_version = sys.version.split()[0]
pytorch_version = torch.__version__

rows = []

for fix in fixtures:
    img_path = fix["fixture_name"]
    img = Image.open(img_path).convert("RGB")
    
    for crop_id in crops:
        entry = engine.get_model_entry(crop_id)
        net, slot = engine.load_model(crop_id)
        
        # Checkpoint SHA-256
        phys_dir = "Black_Pepper" if crop_id == "Black_Pepper" else crop_id
        ckpt_sha256 = checkpoint_hashes.get(phys_dir, "UNKNOWN")
        
        # Class mapping hash
        classes_json = json.dumps(entry.classes, sort_keys=True)
        class_mapping_hash = hashlib.sha256(classes_json.encode("utf-8")).hexdigest()
        
        # Preprocessing hash
        mean = getattr(entry, "mean", [0.485, 0.456, 0.406])
        std = getattr(entry, "std", [0.229, 0.224, 0.225])
        size = getattr(entry, "image_size", 224)
        prep_dict = {"mean": mean, "std": std, "size": size}
        prep_json = json.dumps(prep_dict, sort_keys=True)
        prep_hash = hashlib.sha256(prep_json.encode("utf-8")).hexdigest()
        
        transform = T.Compose([
            T.Resize((size, size)),
            T.ToTensor(),
            T.Normalize(mean=mean, std=std)
        ])
        
        tensor = transform(img).unsqueeze(0).to(engine.device)
        
        with torch.no_grad():
            output = net(tensor)
            if hasattr(output, "logits"):
                logits_tensor = output.logits[0].cpu().numpy().astype(np.float32)
            else:
                logits_tensor = output[0].cpu().numpy().astype(np.float32)
                
            probs_tensor = torch.softmax(torch.from_numpy(logits_tensor), dim=-1).numpy()
            
        # Save NPY binary
        fix_slug = Path(img_path).name.replace(".jpg", "")
        if "fixtures" in img_path:
            fix_slug = "unit_fixture"
        else:
            fix_slug = "root_leaf"
        npy_filename = f"logits_{fix_slug}_{crop_id}.npy"
        np.save(npy_dir / npy_filename, logits_tensor)
        
        # Exact round-trip float32 strings (%.9g)
        raw_logits_float32 = ";".join([f"{x:.9g}" for x in logits_tensor])
        
        top_k_indices = np.argsort(probs_tensor)[::-1][:min(5, len(probs_tensor))]
        top1_idx = top_k_indices[0]
        top1_class = entry.classes[top1_idx]
        top1_label = entry.labels[top1_idx] if hasattr(entry, "labels") and entry.labels else top1_class
        top1_conf = float(probs_tensor[top1_idx])
        
        top5_summary = []
        for idx in top_k_indices:
            top5_summary.append(f"{entry.classes[idx]}:{probs_tensor[idx]:.9g}")
            
        rows.append({
            "fixture_name": fix["fixture_name"],
            "fixture_sha256": fix["fixture_sha256"],
            "crop_id": crop_id,
            "checkpoint_sha256": ckpt_sha256,
            "model_arch": entry.arch,
            "class_mapping_sha256": class_mapping_hash,
            "preprocessing_config_sha256": prep_hash,
            "python_version": python_version,
            "pytorch_version": pytorch_version,
            "source_commit": source_commit,
            "top1_class_id": top1_class,
            "top1_label": top1_label,
            "top1_confidence_float32": f"{top1_conf:.9g}",
            "top5_classes_float32": "|".join(top5_summary),
            "raw_logits_float32_str": raw_logits_float32,
            "binary_npy_file": npy_filename
        })
        
        del net
        engine.unload_model(crop_id)

csv_file = "GARI_PARITY_RAW_FLOAT32.csv"
fieldnames = [
    "fixture_name",
    "fixture_sha256",
    "crop_id",
    "checkpoint_sha256",
    "model_arch",
    "class_mapping_sha256",
    "preprocessing_config_sha256",
    "python_version",
    "pytorch_version",
    "source_commit",
    "top1_class_id",
    "top1_label",
    "top1_confidence_float32",
    "top5_classes_float32",
    "raw_logits_float32_str",
    "binary_npy_file"
]

with open(csv_file, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)

print(f"Generated {csv_file} with {len(rows)} entries and exact %.9g float32 precision.")
engine.unload_all()
