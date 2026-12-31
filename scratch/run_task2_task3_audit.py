import os
import sys
import json
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def audit_task2():
    print("=== TASK 2: THRESHOLD AUDIT ===")
    thresholds = [
        {
            "name": "Target Crop Probability Floor (15%)",
            "file": "gari_inference_engine.py",
            "line": 1722,
            "condition": "(top1_idx not in target_indices) and (target_prob < 0.15)",
            "math_definition": r"P(target_crop | Model_tong) = \sum_{c \in classes(crop)} P(c) < 0.15",
            "calibration_status": "UNBOUNDED HEURISTIC (No ROC/PR validation)",
            "false_acceptance_risk": "Alien leaves with weak accidental activation (>= 15%) slip past filter.",
            "false_rejection_risk": "Atypical or heavily diseased target leaves with diffuse softmax (< 15%) are falsely rejected."
        },
        {
            "name": "Tomato Alien Filter for Black Pepper (50%)",
            "file": "gari_inference_engine.py",
            "line": 1775,
            "condition": "tomato_prob >= 0.50",
            "math_definition": r"P(Tomato | Model_tong) = \sum_{c \in Tomato} P(c) \ge 0.50",
            "calibration_status": "HEURISTIC WORKAROUND (Specific to Tomato-Pepper confusion)",
            "false_acceptance_risk": "All other alien leaves (Coffee, Potato < 50%, Maize, weeds) pass unchecked into Black Pepper specialist.",
            "false_rejection_risk": "Severe necrotic pepper leaves resembling tomato blight could theoretically be falsely rejected if tomato_prob >= 0.50."
        },
        {
            "name": "Specialist Confidence Floor (40%)",
            "file": "gari_inference_engine.py",
            "line": 1825,
            "condition": "conf_val < 0.40",
            "math_definition": r"\max_{c} Softmax(z_c) < 0.40",
            "calibration_status": "UNBOUNDED HEURISTIC",
            "false_acceptance_risk": "Closed-set ConvNeXt models routinely produce 60-90% confidence on completely OOD crops (e.g. Coffee->Tomato: 69.52%), bypassing this floor.",
            "false_rejection_risk": "Mild/early stage genuine infections with lower top-1 confidence (< 0.40) are falsely rejected as unverified."
        },
        {
            "name": "Specialist Top-2 Margin Floor (0.10)",
            "file": "gari_inference_engine.py",
            "line": 1824,
            "condition": "conf_val < 0.50 and margin < 0.10",
            "math_definition": r"top1\_conf - top2\_conf < 0.10 \text{ when } top1\_conf < 0.50",
            "calibration_status": "UNBOUNDED HEURISTIC",
            "false_acceptance_risk": "Does not protect against confident single-class hallucinations on OOD images.",
            "false_rejection_risk": "Co-infections or borderline disease stages with competing top-2 predictions are rejected."
        },
        {
            "name": "Optical Quality Laplacian Variance (15000.0)",
            "file": "gari_inference_engine.py",
            "line": 301,
            "condition": "lap_var > 15000.0",
            "math_definition": r"\mathrm{Var}(\Delta I) > 15000",
            "calibration_status": "EMPIRICAL CUTOFF",
            "false_acceptance_risk": "High noise with variance <= 15000 passes as normal image.",
            "false_rejection_risk": "Ultra-sharp macro images of fine leaf veins, serrated margins, or high-contrast natural textures exceed 15000 and are rejected as IMAGE_QUALITY_LOW."
        },
        {
            "name": "Rice Blade Aspect Ratio (1.25)",
            "file": "gari_crop_registry.py",
            "line": 473,
            "condition": "aspect_ratio < 1.25 and w >= 256 and h >= 256 where aspect_ratio = max(w, h)/min(w, h)",
            "math_definition": r"\max(W_{img}, H_{img}) / \min(W_{img}, H_{img}) < 1.25",
            "calibration_status": "GEOMETRICALLY FLAWED (Measures camera image frame, NOT leaf contour)",
            "false_acceptance_risk": "A broad leaf (e.g. tomato) photographed in a portrait/landscape aspect ratio > 1.25 passes this check easily.",
            "false_rejection_risk": "A genuine rice leaf photographed in 1:1 square crop (e.g. Instagram/camera square mode) has aspect_ratio = 1.00 < 1.25 and is ALWAYS rejected as MISMATCH_SUSPECTED!"
        }
    ]
    with open("scratch/task2_threshold_audit.json", "w", encoding="utf-8") as f:
        json.dump(thresholds, f, indent=2)
    print("Task 2 thresholds dumped successfully.")

def audit_task3():
    print("=== TASK 3: IMAGE QUALITY & MORPHOLOGY AUDIT ===")
    from gari_crop_registry import HeuristicCropVerifier
    from gari_inference_engine import validate_leaf_gate

    verifier = HeuristicCropVerifier()

    # Test 3.1: Aspect ratio sensitivity to image dimensions vs leaf content
    # 1. Square image (512x512) containing an elongated vertical bar (simulated rice leaf)
    sq_rice = Image.new("RGB", (512, 512), (255, 255, 255))
    for y in range(31, 481):
        for x in range(236, 276):
            sq_rice.putpixel((x, y), (34, 139, 34))

    res_sq_rice = verifier.verify_crop_match(sq_rice, "rice")
    
    # 2. Rectangular image (256x640) containing a broad circular circle (simulated tomato leaf)
    rect_broad = Image.new("RGB", (256, 640), (255, 255, 255))
    for y in range(220, 420):
        for x in range(28, 228):
            if (x - 128)**2 + (y - 320)**2 <= 100**2:
                rect_broad.putpixel((x, y), (34, 139, 34))
                
    res_rect_broad_tomato = verifier.verify_crop_match(rect_broad, "tomato")
    res_rect_broad_rice = verifier.verify_crop_match(rect_broad, "rice")

    # 3. Rotations of genuine test leaf
    test_leaf_path = "test_fixtures_colab/test_leaf.jpg"
    test_leaf = Image.open(test_leaf_path)
    rot_0 = test_leaf
    rot_45 = test_leaf.rotate(45, expand=True)
    rot_90 = test_leaf.rotate(90, expand=True)

    res_rot_0 = verifier.verify_crop_match(rot_0, "rice")
    res_rot_45 = verifier.verify_crop_match(rot_45, "rice")
    res_rot_90 = verifier.verify_crop_match(rot_90, "rice")

    # Test 3.2: Laplacian variance across real, blurred, low-light, multiple leaves, and synthetic textures
    test_cases = [
        ("Sharp leaf (tomato_early_blight.jpg)", "test_fixtures_colab/tomato_early_blight.jpg"),
        ("Blurry leaf (9_blurry_leaf.jpg)", "test_fixtures_colab/9_blurry_leaf.jpg"),
        ("Low light leaf (10_low_light_leaf.jpg)", "test_fixtures_colab/10_low_light_leaf.jpg"),
        ("Multiple leaves (11_multiple_leaves.jpg)", "data/test_samples_17/11_multiple_leaves.jpg"),
        ("Non-leaf (5_non_leaf.jpg)", "test_fixtures_colab/5_non_leaf.jpg"),
    ]

    lap_results = []
    for label, p in test_cases:
        if os.path.exists(p):
            im = Image.open(p)
            eval_res = validate_leaf_gate(im)
            lap_results.append({
                "label": label,
                "path": p,
                "size": im.size,
                "status": eval_res.get("status"),
                "score": eval_res.get("score"),
                "metrics": eval_res.get("metrics"),
                "decision_rule": eval_res.get("decision_rule")
            })

    # Synthetic checkerboard pattern
    chk = Image.new("L", (256, 256), 0)
    for y in range(256):
        for x in range(256):
            if (x % 2 == 0) ^ (y % 2 == 0):
                chk.putpixel((x, y), 255)
    chk_rgb = chk.convert("RGB")
    eval_chk = validate_leaf_gate(chk_rgb)
    lap_results.append({
        "label": "High-frequency checkerboard (256x256)",
        "path": "synthetic",
        "size": chk_rgb.size,
        "status": eval_chk.get("status"),
        "score": eval_chk.get("score"),
        "metrics": eval_chk.get("metrics"),
        "decision_rule": eval_chk.get("decision_rule")
    })

    task3_data = {
        "aspect_ratio_tests": {
            "square_rice_leaf_in_square_image": {
                "img_size": sq_rice.size,
                "content": "elongated rice blade (aspect > 10)",
                "morphology_result": res_sq_rice
            },
            "broad_circular_leaf_in_tall_image": {
                "img_size": rect_broad.size,
                "content": "circular broad leaf (aspect = 1.0)",
                "tomato_morphology_result": res_rect_broad_tomato,
                "rice_morphology_result": res_rect_broad_rice
            },
            "rotations_of_test_leaf": {
                "rot_0": {"size": rot_0.size, "result": res_rot_0},
                "rot_45": {"size": rot_45.size, "result": res_rot_45},
                "rot_90": {"size": rot_90.size, "result": res_rot_90}
            }
        },
        "optical_quality_tests": lap_results
    }

    with open("scratch/task3_morphology_quality_audit.json", "w", encoding="utf-8") as f:
        json.dump(task3_data, f, indent=2)
    print("Task 3 morphology & optical audit completed and saved.")

if __name__ == "__main__":
    audit_task2()
    audit_task3()
