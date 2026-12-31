import sys
sys.path.insert(0, ".")
import os
import json
import numpy as np
import torch
import torchvision.transforms as T
from PIL import Image
from pathlib import Path

# Import pre-optimization engine from scratch/pre_opt_engine.py
import importlib.util
spec_pre = importlib.util.spec_from_file_location("pre_opt_engine", "scratch/pre_opt_engine.py")
pre_mod = importlib.util.module_from_spec(spec_pre)
spec_pre.loader.exec_module(pre_mod)
PreOptEngine = pre_mod.GariInferenceEngine

# Import post-optimization engine from current working directory
from gari_inference_engine import GariInferenceEngine as PostOptEngine

print("Initializing Pre-Optimization Engine (MAX_CACHED=3, IDLE=300s)...")
pre_engine = PreOptEngine(models_dir=Path("models"))
print("Initializing Post-Optimization Engine (MAX_CACHED=1, IDLE=120s, lifecycle eviction callback)...")
post_engine = PostOptEngine(models_dir=Path("models"))

fixtures = [
    {
        "fixture_name": "tests/fixtures/test_leaf.jpg",
        "description": "Synthetic unit test green leaf fixture (6,109 bytes)"
    },
    {
        "fixture_name": "test_leaf.jpg",
        "description": "Root test leaf image with real necrotic spots (11,797 bytes)"
    }
]

crops = ["Tomato", "Coffee", "Black_Pepper", "Rice", "Maize"]
results = []

for fix in fixtures:
    img_path = fix["fixture_name"]
    img = Image.open(img_path).convert("RGB")
    
    for crop_id in crops:
        print(f"\n--- Testing Parity: Crop={crop_id}, Fixture={img_path} ---")
        
        # 1. Pre-optimization run
        pre_entry = pre_engine.get_model_entry(crop_id)
        pre_net, _ = pre_engine.load_model(crop_id)
        
        # Build transform
        mean = getattr(pre_entry, "mean", [0.485, 0.456, 0.406])
        std = getattr(pre_entry, "std", [0.229, 0.224, 0.225])
        size = getattr(pre_entry, "image_size", 224)
        transform = T.Compose([
            T.Resize((size, size)),
            T.ToTensor(),
            T.Normalize(mean=mean, std=std)
        ])
        
        tensor = transform(img).unsqueeze(0).to(pre_engine.device)
        
        with torch.no_grad():
            out_pre = pre_net(tensor)
            if hasattr(out_pre, "logits"):
                logits_pre = out_pre.logits[0].cpu().numpy().astype(np.float32)
            else:
                logits_pre = out_pre[0].cpu().numpy().astype(np.float32)
            probs_pre = torch.softmax(torch.from_numpy(logits_pre), dim=-1).numpy()
            
        pre_engine.unload_model(crop_id)
        del pre_net
        
        # 2. Post-optimization run
        post_entry = post_engine.get_model_entry(crop_id)
        post_net, _ = post_engine.load_model(crop_id)
        
        with torch.no_grad():
            out_post = post_net(tensor)
            if hasattr(out_post, "logits"):
                logits_post = out_post.logits[0].cpu().numpy().astype(np.float32)
            else:
                logits_post = out_post[0].cpu().numpy().astype(np.float32)
            probs_post = torch.softmax(torch.from_numpy(logits_post), dim=-1).numpy()
            
        post_engine.unload_model(crop_id)
        del post_net
        
        # Calculate differences
        delta_logits = np.abs(logits_pre - logits_post)
        max_delta_logit = float(np.max(delta_logits))
        mean_delta_logit = float(np.mean(delta_logits))
        
        delta_probs = np.abs(probs_pre - probs_post)
        max_delta_prob = float(np.max(delta_probs))
        mean_delta_prob = float(np.mean(delta_probs))
        
        top1_pre_idx = int(np.argmax(probs_pre))
        top1_post_idx = int(np.argmax(probs_post))
        top1_pre_class = pre_entry.classes[top1_pre_idx]
        top1_post_class = post_entry.classes[top1_post_idx]
        top1_match = (top1_pre_class == top1_post_class)
        
        top5_pre = [pre_entry.classes[i] for i in np.argsort(probs_pre)[::-1][:5]]
        top5_post = [post_entry.classes[i] for i in np.argsort(probs_post)[::-1][:5]]
        top5_match = (top5_pre == top5_post)
        
        res_item = {
            "fixture": img_path,
            "crop": crop_id,
            "arch": pre_entry.arch,
            "max_delta_logit": max_delta_logit,
            "mean_delta_logit": mean_delta_logit,
            "max_delta_prob": max_delta_prob,
            "mean_delta_prob": mean_delta_prob,
            "top1_pre_class": top1_pre_class,
            "top1_post_class": top1_post_class,
            "top1_pre_conf": float(probs_pre[top1_pre_idx]),
            "top1_post_conf": float(probs_post[top1_post_idx]),
            "top1_match": top1_match,
            "top5_pre": top5_pre,
            "top5_post": top5_post,
            "top5_match": top5_match,
            "exact_bit_parity": bool(max_delta_logit == 0.0)
        }
        results.append(res_item)
        print(f"Result: max_delta_logit={max_delta_logit:.9g}, max_delta_prob={max_delta_prob:.9g}, top1_match={top1_match}, exact_bit_parity={res_item['exact_bit_parity']}")

# Clean up engines
pre_engine.unload_all()
post_engine.unload_all()

# Write JSON results
with open("scratch/true_prepost_parity_results.json", "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2)

print("\nSaved scratch/true_prepost_parity_results.json")
