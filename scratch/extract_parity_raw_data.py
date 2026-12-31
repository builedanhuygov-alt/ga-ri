import sys
sys.path.insert(0, ".")
import csv
import json
import torch
import torchvision.transforms as T
from PIL import Image
from pathlib import Path
from gari_inference_engine import GariInferenceEngine

engine = GariInferenceEngine()

fixtures = [
    {
        "fixture_name": "tests/fixtures/test_leaf.jpg",
        "sha256": "139a8f22b737c029d06ada773a03359f9976831feb7fd66e9e39b59f41f331f7",
        "description": "Synthetic unit test green leaf fixture (6,109 bytes)"
    },
    {
        "fixture_name": "test_leaf.jpg",
        "sha256": "3320c46706d434c028aa93fde868140c48604a328844f2b1c553d020bdc9db06",
        "description": "Root test leaf image with real necrotic spots (11,797 bytes)"
    }
]

crops_to_evaluate = ["Tomato", "Coffee", "Black_Pepper", "Rice", "Maize"]

results = []

for fix in fixtures:
    img_path = fix["fixture_name"]
    img = Image.open(img_path).convert("RGB")
    
    for crop_id in crops_to_evaluate:
        entry = engine.get_model_entry(crop_id)
        net, slot = engine.load_model(crop_id)
        
        # Preprocessing standard
        mean = getattr(entry, "mean", [0.485, 0.456, 0.406])
        std = getattr(entry, "std", [0.229, 0.224, 0.225])
        size = getattr(entry, "image_size", 224)
        
        transform = T.Compose([
            T.Resize((size, size)),
            T.ToTensor(),
            T.Normalize(mean=mean, std=std)
        ])
        
        tensor = transform(img).unsqueeze(0).to(engine.device)
        
        with torch.no_grad():
            output = net(tensor)
            if hasattr(output, "logits"):
                logits = output.logits
            else:
                logits = output
            probs = torch.softmax(logits, dim=-1)[0]
            
        top_k = torch.topk(probs, k=min(5, len(probs)))
        
        top1_idx = top_k.indices[0].item()
        top1_conf = top_k.values[0].item()
        top1_class = entry.classes[top1_idx]
        top1_label = entry.labels[top1_idx] if hasattr(entry, "labels") and entry.labels else top1_class
        
        top_predictions_summary = []
        for i in range(len(top_k.indices)):
            idx = top_k.indices[i].item()
            c_name = entry.classes[idx]
            c_prob = top_k.values[i].item()
            top_predictions_summary.append(f"{c_name}:{c_prob:.6f}")
            
        raw_logits_str = ";".join([f"{l.item():.4f}" for l in logits[0]])
        
        results.append({
            "fixture_name": fix["fixture_name"],
            "fixture_sha256": fix["sha256"],
            "crop_id": crop_id,
            "model_arch": entry.arch,
            "weight_file": "model.safetensors",
            "top1_class_id": top1_class,
            "top1_label": top1_label,
            "top1_confidence": f"{top1_conf:.6f}",
            "top_5_classes": "|".join(top_predictions_summary),
            "raw_logits": raw_logits_str
        })
        
        del net
        engine.unload_model(crop_id)

# Write CSV
csv_file = "GARI_PARITY_RAW_RESULTS.csv"
fieldnames = [
    "fixture_name",
    "fixture_sha256",
    "crop_id",
    "model_arch",
    "weight_file",
    "top1_class_id",
    "top1_label",
    "top1_confidence",
    "top_5_classes",
    "raw_logits"
]

with open(csv_file, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(results)

print(f"Successfully generated {csv_file} with {len(results)} rows.")
engine.unload_all()
