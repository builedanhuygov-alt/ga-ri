import sys
import json
from pathlib import Path
from PIL import Image
import torch

WORKSPACE_DIR = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(WORKSPACE_DIR))

from gari_inference_engine import engine
from gari_crop_registry import resolve_canonical_crop
import gari_quota

# Images to test
test_specs = [
    {
        "id": "IMG-01",
        "description": "Coffee image -> Coffee specialist",
        "crop_id": "coffee",
        "img_path": WORKSPACE_DIR / "data" / "field_dataset" / "images" / "field_1793374087037_1a78f2_coffee.jpg",
        "ground_truth": "Coffea arabica (Cà phê) - Genuine field leaf from Gia Lai",
        "source": "data/field_dataset/images/field_1793374087037_1a78f2_coffee.jpg"
    },
    {
        "id": "IMG-02",
        "description": "Tea image -> Coffee specialist",
        "crop_id": "coffee",
        "img_path": None,
        "ground_truth": "NO VERIFIED TEA FIXTURE EXISTS IN WORKSPACE",
        "source": "None"
    },
    {
        "id": "IMG-03",
        "description": "Avocado image -> Coffee specialist",
        "crop_id": "coffee",
        "img_path": None,
        "ground_truth": "NO VERIFIED AVOCADO FIXTURE EXISTS IN WORKSPACE",
        "source": "None"
    },
    {
        "id": "IMG-04",
        "description": "Black Pepper image -> Black Pepper specialist",
        "crop_id": "black_pepper",
        "img_path": WORKSPACE_DIR / "test_fixtures_colab" / "pepper_healthy.jpg",
        "ground_truth": "Piper nigrum / Capsicum annuum - Genuine test leaf fixture (labeled pepper_healthy)",
        "source": "test_fixtures_colab/pepper_healthy.jpg"
    },
    {
        "id": "IMG-05",
        "description": "Rice image (elongated blade crop) -> Rice specialist",
        "crop_id": "rice",
        "img_path": "rice_blade_crop", # Crop of elongated leaf
        "ground_truth": "Oryza sativa / elongated leaf morphology (synthesized / cropped blade)",
        "source": "Elongated blade (aspect ratio 2.5) from coffee field fixture"
    },
    {
        "id": "IMG-06",
        "description": "Tomato image -> Tomato specialist",
        "crop_id": "tomato",
        "img_path": WORKSPACE_DIR / "test_fixtures_colab" / "tomato_early_blight.jpg",
        "ground_truth": "Solanum lycopersicum (Cà chua) - PlantVillage Early blight",
        "source": "test_fixtures_colab/tomato_early_blight.jpg"
    },
    {
        "id": "IMG-07",
        "description": "Maize test leaf -> Maize specialist",
        "crop_id": "maize",
        "img_path": WORKSPACE_DIR / "test_fixtures_colab" / "test_leaf.jpg",
        "ground_truth": "Test leaf fixture (PlantVillage leaf)",
        "source": "test_fixtures_colab/test_leaf.jpg"
    }
]

print("=" * 80)
print("AUDITING TASK 1: NEGATIVE ALIEN FILTER & CROP ROUTING PATHS")
print("=" * 80)

# Load Model tong
with engine.use_model("Model tong") as (vit_net, vit_entry):
    vit_classes = list(vit_entry.classes)

results = []

for spec in test_specs:
    print(f"\n--- Testing: {spec['id']} - {spec['description']} ---")
    if spec["img_path"] is None:
        rec = {
            "test_id": spec["id"],
            "description": spec["description"],
            "ground_truth": spec["ground_truth"],
            "source": spec["source"],
            "fixture_status": "FIXTURE_NOT_FOUND",
            "model_tong_top1": None,
            "target_crop_prob": None,
            "top5_classes": [],
            "specialist_prediction": None,
            "final_api_state": "N/A",
            "quota_change": 0
        }
        results.append(rec)
        print("Status: FIXTURE_NOT_FOUND (Ground truth strictly preserved)")
        continue

    if spec["img_path"] == "rice_blade_crop":
        base_p = WORKSPACE_DIR / "data" / "field_dataset" / "images" / "field_1793374087037_1a78f2_coffee.jpg"
        img = Image.open(base_p).convert("RGB").crop((0, 0, 100, 250))
    else:
        img = Image.open(spec["img_path"]).convert("RGB")

    # 1. Model tong inference
    with engine.use_model("Model tong") as (vit_net, vit_entry):
        tensor_vit = vit_entry.preprocess(img).to(engine.device)
        with torch.no_grad():
            out_vit = vit_net(tensor_vit)
            logits_vit = out_vit.logits if hasattr(out_vit, "logits") else out_vit
            probs_vit = torch.softmax(logits_vit, dim=1)[0].cpu()

    top1_idx = torch.argmax(probs_vit).item()
    top1_class = vit_classes[top1_idx]
    top1_prob = float(probs_vit[top1_idx].item())

    # Target crop probability on Model tong
    crop_id = spec["crop_id"]
    target_kw = {
        "coffee": "coffee",
        "black_pepper": "pepper",
        "rice": "rice",
        "tomato": "tomato",
        "maize": "corn"
    }.get(crop_id, crop_id)

    target_indices = [i for i, c in enumerate(vit_classes) if target_kw in c.lower()]
    target_prob = float(probs_vit[target_indices].sum().item()) if target_indices else 0.0

    # Sort all 38 classes
    indexed_probs = [(vit_classes[i], float(probs_vit[i].item())) for i in range(len(vit_classes))]
    indexed_probs.sort(key=lambda x: x[1], reverse=True)

    # 2. Engine prediction (Specialist + API state + Quota)
    test_client = f"client_task1_audit_{spec['id']}"
    gari_quota.reset_quota_for_test(test_client, custom_used=0)
    q_before = gari_quota.get_quota_status(test_client)["used_count"]

    pred_res = engine.predict(img, crop_id=crop_id)

    # Deduct quota if success == True
    if pred_res.get("success", False) and pred_res.get("quota_deducted", False):
        gari_quota.deduct_quota_atomic(test_client)
    q_after = gari_quota.get_quota_status(test_client)["used_count"]
    q_change = q_after - q_before

    rec = {
        "test_id": spec["id"],
        "description": spec["description"],
        "crop_id": crop_id,
        "ground_truth": spec["ground_truth"],
        "source": str(spec["source"]),
        "fixture_status": "VERIFIED_EXISTS",
        "model_tong_top1": f"{top1_class} ({top1_prob*100:.2f}%)",
        "target_crop_prob": round(target_prob, 4),
        "target_crop_prob_percent": f"{target_prob*100:.2f}%",
        "top5_classes": indexed_probs[:5],
        "full_38_distribution": {c: round(p, 6) for c, p in indexed_probs},
        "specialist_model": pred_res.get("model_id"),
        "specialist_prediction": pred_res.get("prediction"),
        "specialist_disease_id": pred_res.get("disease_id"),
        "specialist_confidence": pred_res.get("confidence"),
        "final_api_state": pred_res.get("validation_state"),
        "success": pred_res.get("success"),
        "quota_deducted": pred_res.get("quota_deducted"),
        "quota_change": q_change
    }
    results.append(rec)
    print(f"Model tong Top-1: {rec['model_tong_top1']}")
    print(f"Target crop '{target_kw}' probability: {rec['target_crop_prob_percent']}")
    print(f"Specialist model: {rec['specialist_model']}")
    print(f"Final state: {rec['final_api_state']} (success={rec['success']})")
    print(f"Quota change: {q_change}")

out_file = WORKSPACE_DIR / "scratch" / "task1_negative_filter_audit.json"
out_file.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\nSaved full results to {out_file}")
