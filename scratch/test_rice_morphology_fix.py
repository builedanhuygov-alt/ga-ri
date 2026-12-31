import os
import sys
import json
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gari_crop_registry import HeuristicCropVerifier

def run_rice_morphology_tests():
    verifier = HeuristicCropVerifier()
    results = []

    # 1. Base leaf image: genuine test leaf
    test_leaf_p = "test_fixtures_colab/test_leaf.jpg"
    base_im = Image.open(test_leaf_p)

    # Test 1A: Square frame (512x512)
    im_sq = base_im.resize((512, 512))
    res_sq = verifier.verify_crop_match(im_sq, "rice")
    results.append({
        "case": "1A. Square Frame (512x512)",
        "dimensions": im_sq.size,
        "result": res_sq,
        "is_rejected": res_sq.get("is_match") is False
    })

    # Test 1B: Landscape frame (800x400)
    im_land = base_im.resize((800, 400))
    res_land = verifier.verify_crop_match(im_land, "rice")
    results.append({
        "case": "1B. Landscape Frame (800x400)",
        "dimensions": im_land.size,
        "result": res_land,
        "is_rejected": res_land.get("is_match") is False
    })

    # Test 2: Rotations (0, 45, 90 deg)
    for deg in [0, 45, 90]:
        im_rot = base_im.rotate(deg, expand=True)
        res_rot = verifier.verify_crop_match(im_rot, "rice")
        results.append({
            "case": f"2. Rotation {deg} deg",
            "dimensions": im_rot.size,
            "result": res_rot,
            "is_rejected": res_rot.get("is_match") is False
        })

    # Test 3: Cropped leaf (center 150x150 of 256x256)
    im_crop = base_im.crop((50, 50, 200, 200))
    res_crop = verifier.verify_crop_match(im_crop, "rice")
    results.append({
        "case": "3. Cropped Leaf (Close-up center)",
        "dimensions": im_crop.size,
        "result": res_crop,
        "is_rejected": res_crop.get("is_match") is False
    })

    # Test 4: Multiple leaves
    mult_p = "data/test_samples_17/11_multiple_leaves.jpg"
    if os.path.exists(mult_p):
        im_mult = Image.open(mult_p)
        res_mult = verifier.verify_crop_match(im_mult, "rice")
        results.append({
            "case": "4. Multiple Leaves",
            "dimensions": im_mult.size,
            "result": res_mult,
            "is_rejected": res_mult.get("is_match") is False
        })

    # Test 5: Partial occlusion (50% covered by black box)
    im_occ = base_im.copy()
    for y in range(0, 128):
        for x in range(0, 256):
            im_occ.putpixel((x, y), (0, 0, 0))
    res_occ = verifier.verify_crop_match(im_occ, "rice")
    results.append({
        "case": "5. Partial Occlusion (Top half blacked out)",
        "dimensions": im_occ.size,
        "result": res_occ,
        "is_rejected": res_occ.get("is_match") is False
    })

    # Test 6: Resolutions (256x256, 512x512, 1024x1024)
    for res_dim in [256, 512, 1024]:
        im_res = base_im.resize((res_dim, res_dim))
        res_scale = verifier.verify_crop_match(im_res, "rice")
        results.append({
            "case": f"6. Resolution {res_dim}x{res_dim}",
            "dimensions": im_res.size,
            "result": res_scale,
            "is_rejected": res_scale.get("is_match") is False
        })

    # Test 7: Simulated isolated circular leaf (clear broad leaf non-rice)
    circ_im = Image.new("RGB", (512, 512), (255, 255, 255))
    for y in range(512):
        for x in range(512):
            if (x - 256)**2 + (y - 256)**2 <= 140**2:
                circ_im.putpixel((x, y), (34, 139, 34))
    res_circ = verifier.verify_crop_match(circ_im, "rice")
    results.append({
        "case": "7. Isolated Broad Circular Leaf Silhouette",
        "dimensions": circ_im.size,
        "result": res_circ,
        "is_rejected": res_circ.get("is_match") is False
    })

    with open("scratch/task3_rice_morphology_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print("Rice morphology test execution finished.")
    for r in results:
        status = r["result"].get("verification_status")
        rej = r["is_rejected"]
        print(f"[{'REJECTED' if rej else 'UNVERIFIED'}] {r['case']} -> {status}")

if __name__ == "__main__":
    run_rice_morphology_tests()
