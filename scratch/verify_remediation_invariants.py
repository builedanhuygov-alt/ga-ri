import os
import sys
import json
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gari_inference_engine import GariInferenceEngine

def test_remediation():
    engine = GariInferenceEngine()
    print("Engine loaded.")

    # 1. IMG-01 Reproduction: Coffee leaf (Model tong top-1 Potato at 98.37%)
    coffee_p = "data/field_dataset/images/field_1793374087037_1a78f2_coffee.jpg"
    im_coffee = Image.open(coffee_p)
    res_coffee = engine.predict(im_coffee, crop_id="coffee")
    print("\n--- TEST 1: Coffee with Potato top-1 ---")
    print("Success:", res_coffee["success"])
    print("Validation state:", res_coffee["validation_state"])
    print("Quota deducted:", res_coffee["quota_deducted"])
    print("Disease ID:", res_coffee["disease_id"])
    print("Disease name vi:", res_coffee["disease_name_vi"])
    print("Prediction:", res_coffee["prediction"])
    print("Has recommendations:", "recommendations" in res_coffee and len(res_coffee["recommendations"]) > 0)
    print("Is verified:", res_coffee["is_verified"])
    assert res_coffee["success"] is False
    assert res_coffee["validation_state"] in ("CROP_MISMATCH_SUSPECTED", "CROP_MISMATCH_UNVERIFIED")
    assert res_coffee["quota_deducted"] is False
    assert res_coffee["disease_id"] is None
    assert len(res_coffee.get("recommendations", [])) == 0

    # 2. Bell Pepper fixture -> Black Pepper specialist
    pepper_p = "test_fixtures_colab/pepper_healthy.jpg"
    im_pepper = Image.open(pepper_p)
    res_pepper_as_black = engine.predict(im_pepper, crop_id="black_pepper")
    print("\n--- TEST 2: Bell Pepper image into Black Pepper specialist ---")
    print("Success:", res_pepper_as_black["success"])
    print("Validation state:", res_pepper_as_black["validation_state"])
    print("Quota deducted:", res_pepper_as_black["quota_deducted"])
    print("Disease ID:", res_pepper_as_black["disease_id"])
    print("Prediction:", res_pepper_as_black["prediction"])
    assert res_pepper_as_black["success"] is False
    assert res_pepper_as_black["validation_state"] in ("CROP_MISMATCH_SUSPECTED", "CROP_MISMATCH_UNVERIFIED")
    assert res_pepper_as_black["quota_deducted"] is False
    assert res_pepper_as_black["disease_id"] is None

    # 3. Genuine Bell Pepper fixture -> Bell Pepper model
    res_bell_pepper = engine.predict(im_pepper, crop_id="bell_pepper")
    print("\n--- TEST 3: Bell Pepper image into Bell Pepper model ---")
    print("Success:", res_bell_pepper["success"])
    print("Validation state:", res_bell_pepper["validation_state"])
    print("Quota deducted:", res_bell_pepper["quota_deducted"])
    print("Disease ID:", res_bell_pepper["disease_id"])
    print("Prediction:", res_bell_pepper["prediction"])
    print("Is verified:", res_bell_pepper["is_verified"])
    assert res_bell_pepper["success"] is True
    assert res_bell_pepper["validation_state"] == "DIAGNOSIS_AVAILABLE"
    assert res_bell_pepper["is_verified"] is True
    assert res_bell_pepper["quota_deducted"] is True

    # 4. Tomato leaf -> Tomato specialist
    tomato_p = "test_fixtures_colab/tomato_early_blight.jpg"
    im_tomato = Image.open(tomato_p)
    res_tomato = engine.predict(im_tomato, crop_id="tomato")
    print("\n--- TEST 4: Tomato image into Tomato specialist ---")
    print("Success:", res_tomato["success"])
    print("Validation state:", res_tomato["validation_state"])
    print("Quota deducted:", res_tomato["quota_deducted"])
    print("Disease ID:", res_tomato["disease_id"])
    print("Is verified:", res_tomato["is_verified"])
    assert res_tomato["success"] is True
    assert res_tomato["validation_state"] == "DIAGNOSIS_AVAILABLE"
    assert res_tomato["is_verified"] is True

    # 5. Invariant check: is_verified == False must NEVER have DIAGNOSIS_AVAILABLE
    print("\n--- TEST 5: Global Invariant Check ---")
    for r, name in [(res_coffee, "Coffee"), (res_pepper_as_black, "Bell->Black Pepper"), (res_bell_pepper, "Bell Pepper"), (res_tomato, "Tomato")]:
        if r["is_verified"] is False:
            assert r["validation_state"] != "DIAGNOSIS_AVAILABLE", f"Violation in {name}: is_verified=False but state=DIAGNOSIS_AVAILABLE!"
            assert r["success"] is False, f"Violation in {name}: is_verified=False but success=True!"
            assert r["quota_deducted"] is False, f"Violation in {name}: is_verified=False but quota_deducted=True!"
            assert r["disease_id"] is None, f"Violation in {name}: is_verified=False but disease_id={r['disease_id']}!"
            assert len(r.get("recommendations", [])) == 0, f"Violation in {name}: is_verified=False but recommendations exposed!"
            print(f"PASS: {name} strictly enforces unverified contract.")
        else:
            assert r["validation_state"] == "DIAGNOSIS_AVAILABLE", f"Violation in {name}: is_verified=True but state!=DIAGNOSIS_AVAILABLE!"
            assert r["success"] is True
            print(f"PASS: {name} verified diagnosis available.")

    print("\nALL REMEDIATION INVARIANTS VERIFIED!")

if __name__ == "__main__":
    test_remediation()
