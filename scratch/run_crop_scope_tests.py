import sys
import time
from pathlib import Path

WORKSPACE_DIR = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(WORKSPACE_DIR))

import tests.test_crop_scope_gate as tcs

tests_to_run = [
    ("TC-01: No Crop Selected", tcs.test_case_01_no_crop_selected),
    ("TC-02: Select Coffee", tcs.test_case_02_crop_coffee),
    ("TC-03: Select Black Pepper", tcs.test_case_03_crop_black_pepper),
    ("TC-04: Select Rice", tcs.test_case_04_crop_rice),
    ("TC-05: Select Durian", tcs.test_case_05_crop_durian),
    ("TC-06: Select Tomato", tcs.test_case_06_crop_tomato),
    ("TC-07: Select Chili", tcs.test_case_07_crop_chili),
    ("TC-08: Select Maize", tcs.test_case_08_crop_maize),
    ("TC-09: Non-leaf Image", tcs.test_case_09_non_leaf_image),
    ("TC-10: Low Light / Blurry Image", tcs.test_case_10_low_light_or_blurry_image),
    ("TC-11: Missing Specialist Checkpoint", tcs.test_case_11_missing_specialist_checkpoint),
    ("TC-12: Invalid Crop ID", tcs.test_case_12_invalid_crop_id),
    ("TC-13: Potato Selection", tcs.test_case_13_coffee_leaf_with_potato_selection),
    ("TC-14: Ambiguous Pepper vs Unambiguous Crops", tcs.test_case_14_ambiguous_pepper_vs_unambiguous_crops),
    ("TC-15: API Endpoints Enforce Gate", tcs.test_case_15_api_endpoints_enforce_gate),
    ("TC-16: Bell Pepper OOD Rejection (Potato)", tcs.test_case_16_bell_pepper_ood_rejection),
    ("TC-17: Genuine Bell Pepper Leaf Passes", tcs.test_case_17_genuine_bell_pepper_leaf_passes),
    ("TC-18: Ambiguous 'pepper' Input Halts Gate", tcs.test_case_18_ambiguous_pepper_input_rejected),
    ("TC-19: Unambiguous Specific English Aliases", tcs.test_case_19_unambiguous_aliases),
    ("TC-20: Database Quota Integrity Protection", tcs.test_case_20_database_quota_integrity),
    ("TC-21: Cross-Crop CT-01 (Coffee to Tomato)", tcs.test_case_21_cross_crop_coffee_to_tomato),
    ("TC-22: Cross-Crop CT-04 (Tomato to Black Pepper)", tcs.test_case_22_cross_crop_tomato_to_black_pepper),
    ("TC-23: Cross-Crop CT-03 (Potato to Coffee)", tcs.test_case_23_cross_crop_potato_to_coffee),
    ("TC-24: Cross-Crop CT-02 (Rice to Maize)", tcs.test_case_24_cross_crop_rice_to_maize),
    ("TC-25: Multi-Species / Cluttered Noise", tcs.test_case_25_multi_species_or_cluttered),
    ("TC-26: Replay / Concurrency on Rejection", tcs.test_case_26_concurrent_replay_cross_crop),
]

def run_tc11():
    class DummyMonkeyPatch:
        def setattr(self, target, name, val):
            setattr(target, name, val)
    tcs.test_case_11_missing_specialist_checkpoint(DummyMonkeyPatch())

print("=" * 70)
print("GARI CROP SCOPE GATE & SAFE MODEL ROUTING AUTOMATED TEST SUITE")
print("=" * 70)

passed = 0
failed = 0
results = []

for name, func in tests_to_run:
    t0 = time.perf_counter()
    try:
        if func is None:
            run_tc11()
        else:
            func()
        elapsed = (time.perf_counter() - t0) * 1000.0
        print(f"[{'PASS':4s}] {name:<45} ({elapsed:6.1f} ms)")
        passed += 1
        results.append((name, "PASS", elapsed, None))
    except Exception as exc:
        elapsed = (time.perf_counter() - t0) * 1000.0
        print(f"[{'FAIL':4s}] {name:<45} ({elapsed:6.1f} ms) -> {exc}")
        import traceback
        traceback.print_exc()
        failed += 1
        results.append((name, "FAIL", elapsed, str(exc)))

print("=" * 70)
print(f"TOTAL: {passed + failed} | PASSED: {passed} | FAILED: {failed}")
print("=" * 70)

if failed > 0:
    sys.exit(1)
sys.exit(0)
