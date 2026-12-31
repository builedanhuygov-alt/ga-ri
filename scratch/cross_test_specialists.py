import math
import sys
from pathlib import Path
import torch
from PIL import Image

WORKSPACE_DIR = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(WORKSPACE_DIR))

from gari_inference_engine import engine
from gari_crop_registry import resolve_canonical_crop

# Compute energy score: -T * log(sum(exp(z / T)))
def compute_energy(logits_tensor, T=1.0):
    return -T * torch.logsumexp(logits_tensor / T, dim=-1).item()

# Test cases definition
test_cases = [
    {
        "name": "Case 1: Coffee leaf into Tomato model",
        "crop_requested": "tomato",
        "target_model": "Tomato",
        "image_path": "data/field_dataset/images/field_1793374087037_1a78f2_coffee.jpg",
        "ground_truth": "Coffee (Coffea canephora/arabica) - Diseased Leaf",
    },
    {
        "name": "Case 2: Rice leaf into Maize model",
        "crop_requested": "maize",
        "target_model": "Maize",
        "image_path": "test_lua_xoac_la_virus.jpg",
        "ground_truth": "Rice (Oryza sativa) - Ragged Stunt Virus Leaf",
    },
    {
        "name": "Case 3: Potato leaf into Coffee model",
        "crop_requested": "coffee",
        "target_model": "Coffee",
        "image_path": "test_fixtures_colab/potato_late_blight.jpg",
        "ground_truth": "Potato (Solanum tuberosum) - Late Blight Leaf",
    },
    {
        "name": "Case 4: Tomato leaf into Black Pepper model",
        "crop_requested": "black_pepper",
        "target_model": "Black_Pepper",
        "image_path": "test_fixtures_colab/tomato_early_blight.jpg",
        "ground_truth": "Tomato (Solanum lycopersicum) - Early Blight Leaf",
    },
    {
        "name": "Case 5A: Non-leaf into Coffee model",
        "crop_requested": "coffee",
        "target_model": "Coffee",
        "image_path": "test_fixtures_colab/5_non_leaf.jpg",
        "ground_truth": "Non-leaf (Desk / Keyboard / Room Background)",
    },
    {
        "name": "Case 5B: Non-leaf into Black Pepper model",
        "crop_requested": "black_pepper",
        "target_model": "Black_Pepper",
        "image_path": "test_fixtures_colab/5_non_leaf.jpg",
        "ground_truth": "Non-leaf (Desk / Keyboard / Room Background)",
    },
    {
        "name": "Case 5C: Non-leaf into Rice model",
        "crop_requested": "rice",
        "target_model": "Rice",
        "image_path": "test_fixtures_colab/5_non_leaf.jpg",
        "ground_truth": "Non-leaf (Desk / Keyboard / Room Background)",
    },
    {
        "name": "Case 5D: Non-leaf into Tomato model",
        "crop_requested": "tomato",
        "target_model": "Tomato",
        "image_path": "test_fixtures_colab/5_non_leaf.jpg",
        "ground_truth": "Non-leaf (Desk / Keyboard / Room Background)",
    },
    {
        "name": "Case 5E: Non-leaf into Maize model",
        "crop_requested": "maize",
        "target_model": "Maize",
        "image_path": "test_fixtures_colab/5_non_leaf.jpg",
        "ground_truth": "Non-leaf (Desk / Keyboard / Room Background)",
    },
]

print("=" * 80)
print("GARI SPECIALIST CROP MISMATCH & OOD EMPIRICAL TEST SUITE")
print("=" * 80)

results = []

for tc in test_cases:
    print(f"\n--- Running {tc['name']} ---")
    img_p = Path(tc['image_path'])
    if not img_p.exists():
        print(f"ERROR: Image not found: {img_p}")
        continue
    img = Image.open(img_p)

    # 1. Direct forward pass on target specialist to inspect raw neural outputs
    entry = engine.get_model_entry(tc['target_model'])
    net, entry = engine.load_model(entry.crop_id)
    tensor = entry.preprocess(img).to(engine.device)
    with torch.no_grad():
        out = net(tensor)
        logits = out.logits if hasattr(out, "logits") else out
    
    probs = torch.softmax(logits, dim=1)[0]
    top_k = min(3, len(entry.classes))
    top_vals, top_indices = torch.topk(probs, k=top_k)
    best_idx = top_indices[0].item()
    best_class = entry.classes[best_idx]
    best_prob = top_vals[0].item()
    best_logit = logits[0, best_idx].item()
    energy = compute_energy(logits[0], T=1.0)
    
    top3_details = [
        f"{entry.classes[i]}: prob={p:.4f}, logit={logits[0, i].item():.4f}"
        for i, p in zip(top_indices.tolist(), top_vals.tolist())
    ]

    # 2. End-to-end predict pipeline call (Leaf Gate + Scope Gate + Verifier)
    res = engine.predict(img, crop_id=tc['crop_requested'])

    record = {
        "case_name": tc['name'],
        "ground_truth": tc['ground_truth'],
        "crop_requested": tc['crop_requested'],
        "model_invoked": tc['target_model'],
        "predicted_class": best_class,
        "max_softmax_prob": best_prob,
        "max_logit": best_logit,
        "energy_score": energy,
        "top3_classes": top3_details,
        "pipeline_success": res['success'],
        "pipeline_state": res['validation_state'],
        "pipeline_message": res.get('message') or res.get('description'),
        "quota_deducted": res.get('quota_deducted', False)
    }
    results.append(record)

    print(f"Ground Truth:      {record['ground_truth']}")
    print(f"Model Forced:      {record['model_invoked']} (Classes: {len(entry.classes)})")
    print(f"Raw Prediction:    {record['predicted_class']} (Logit={record['max_logit']:.4f}, MSP={record['max_softmax_prob']*100:.2f}%)")
    print(f"Energy Score:      {record['energy_score']:.4f}")
    print(f"Top 3 Classes:     {'; '.join(top3_details)}")
    print(f"Pipeline State:    {record['pipeline_state']} (Success={record['pipeline_success']}, Quota Deducted={record['quota_deducted']})")
    print(f"Pipeline Message:  {record['pipeline_message']}")

print("\n" + "=" * 80)
print("EMPIRICAL TEST SUITE COMPLETE")
print("=" * 80)
