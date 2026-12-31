import os
import sys
import json
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gari_inference_engine import (
    GariInferenceEngine,
    STATE_NOT_A_LEAF,
    STATE_IMAGE_QUALITY_LOW,
    STATE_CROP_UNCONFIRMED,
    STATE_UNSUPPORTED_CROP,
    STATE_MODEL_UNAVAILABLE,
    STATE_CROP_MISMATCH_SUSPECTED,
    STATE_CROP_MISMATCH_UNVERIFIED,
    STATE_DIAGNOSIS_AVAILABLE
)

def audit_task4():
    print("=== TASK 4: API STATE CONTRACT AUDIT ===")
    engine = GariInferenceEngine()

    states_to_test = [
        ("NOT_A_LEAF", "test_fixtures_colab/5_non_leaf.jpg", "tomato"),
        ("IMAGE_QUALITY_LOW", "test_fixtures_colab/9_blurry_leaf.jpg", "tomato"),
        ("UNSUPPORTED_CROP", "test_fixtures_colab/tomato_early_blight.jpg", "dragonfruit"),
        ("CROP_MISMATCH_SUSPECTED_ALIEN", "test_fixtures_colab/potato_late_blight.jpg", "maize"),
        ("CROP_MISMATCH_SUSPECTED_PEPPER", "test_fixtures_colab/tomato_early_blight.jpg", "black_pepper"),
        ("CROP_MISMATCH_UNVERIFIED_UNCERTAIN", "test_fixtures_colab/test_leaf.jpg", "rice"),
        ("DIAGNOSIS_AVAILABLE_CONFIRMED", "test_fixtures_colab/tomato_early_blight.jpg", "tomato"),
        ("DIAGNOSIS_AVAILABLE_UNVERIFIED_HIGH_CONF", "data/field_dataset/images/field_1793374087037_1a78f2_coffee.jpg", "coffee")
    ]

    results = []

    for test_name, img_path, crop_req in states_to_test:
        if not os.path.exists(img_path):
            print(f"Skipping {test_name}: {img_path} not found")
            continue
        im = Image.open(img_path)
        res = engine.predict(im, crop_id=crop_req)

        val_state = res.get("validation_state")
        success = res.get("success")
        quota_deducted = res.get("quota_deducted")
        has_disease_id = bool(res.get("disease_id"))
        disease_name = res.get("disease_name_vi")
        prediction = res.get("prediction")
        has_treatments = "treatment_recommendations" in res or "treatments" in res or "treatment" in res
        is_verified = res.get("is_verified")
        verification_status = res.get("crop_verification_status")

        results.append({
            "test_name": test_name,
            "crop_requested": crop_req,
            "image_path": img_path,
            "success": success,
            "validation_state": val_state,
            "quota_deducted": quota_deducted,
            "disease_id": res.get("disease_id"),
            "disease_name_vi": disease_name,
            "prediction": prediction,
            "has_treatments": has_treatments,
            "is_verified": is_verified,
            "verification_status": verification_status,
            "full_response_keys": list(res.keys())
        })

    with open("scratch/task4_api_contract_audit.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print("Task 4 API contract audit finished and saved.")

if __name__ == "__main__":
    audit_task4()
