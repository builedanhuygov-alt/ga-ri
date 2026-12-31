import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import json
from PIL import Image, ImageOps
import torch
import numpy as np
from transformers import AutoModelForImageClassification
from gari_inference_engine import validate_leaf_gate

with open("models/Model tong/config.json", "r") as f:
    cfg = json.load(f)
net = AutoModelForImageClassification.from_pretrained("models/Model tong", local_files_only=True)
net.eval()
id2label = cfg["id2label"]

test_cases = [
    ("1. Green Leaf (Lá xanh)", "test_fixtures_colab/pepper_healthy.jpg", "Pepper Healthy"),
    ("2. Yellow Leaf (Lá vàng)", "data/organized/PlantVillage/Tomato__Tomato_YellowLeaf__Curl_Virus/00139ae8-d881-4edb-925f-46584b0bd68c___YLCV_NREC 2944.JPG", "Tomato Yellow Curl"),
    ("3. Brown Necrotic (Vùng nâu)", "test_fixtures_colab/tomato_early_blight.jpg", "Tomato Early Blight"),
    ("4. Non-Leaf Object (Đồ vật)", "data/test_samples_17/8_general_object.jpg", "General Object"),
    ("5. Synthetic Blue (Nền xanh)", "test_fixtures_colab/5_non_leaf.jpg", "Synthetic Blue Non-leaf"),
    ("6. Low Light (Thiếu sáng)", "data/test_samples_17/10_low_light_leaf.jpg", "Low Light Leaf"),
    ("7. Blurry (Ảnh mờ)", "data/test_samples_17/9_blurry_leaf.jpg", "Blurry Leaf"),
    ("8. Multiple Leaves (Nhiều lá)", "data/test_samples_17/11_multiple_leaves.jpg", "Multiple Leaves"),
    ("9. Complex BG (Nền phức tạp)", "data/field_dataset/images/field_1793374087037_1a78f2_coffee.jpg", "Coffee Field Leaf")
]

print("-" * 145)
print(f"{'Trường hợp kiểm thử':30s} | {'Gate Status':12s} | {'Score':6s} | {'Rule kích hoạt':30s} | {'Prod Call?':10s} | {'Top-1 Dự đoán':32s} | {'Raw Score':10s}")
print("-" * 145)

for case_name, p_str, desc in test_cases:
    p = Path(p_str)
    if not p.exists():
        print(f"Missing file: {p_str}")
        continue
    img = Image.open(p)
    gate = validate_leaf_gate(img)
    g_status = gate.get("status", "N/A")
    g_score = f"{gate.get('score', 0.0):.3f}"
    g_rule = gate.get("decision_rule", "N/A")
    
    img_oriented = ImageOps.exif_transpose(img).convert("RGB")
    img_resized = img_oriented.resize((224, 224), Image.BILINEAR)
    mean_arr = np.array([0.5, 0.5, 0.5], dtype=np.float32)
    std_arr = np.array([0.5, 0.5, 0.5], dtype=np.float32)
    x = (np.asarray(img_resized, np.float32) / 255.0 - mean_arr) / std_arr
    tensor = torch.from_numpy(x.transpose(2, 0, 1)).float().unsqueeze(0)
    
    with torch.no_grad():
        out = net(tensor)
        probs = torch.softmax(out.logits, dim=1)[0]
    top1_idx = torch.argmax(probs).item()
    top1_score = probs[top1_idx].item()
    top1_name = id2label[str(top1_idx)]
    
    # In production, if status is NOT_A_LEAF or IMAGE_QUALITY_LOW, model is bypassed
    prod_call = "BLOCKED" if g_status in ("NOT_A_LEAF", "IMAGE_QUALITY_LOW") else "ALLOWED"
    print(f"{case_name:30s} | {g_status:12s} | {g_score:6s} | {g_rule:30s} | {prod_call:10s} | {top1_name:32s} | {top1_score*100:6.2f}%")
print("-" * 145)
