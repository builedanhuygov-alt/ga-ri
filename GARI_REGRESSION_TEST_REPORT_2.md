# GARI REGRESSION TEST REPORT ROUND 2

**Project:** Gari — AI Plant Disease Diagnosis  
**Workspace:** `D:\leaf-diseases-detector-main`  
**Branch:** `feature/crop-scope-gate`  
**Date:** 2026-11-22  
**Test Suite:** `tests/test_crop_scope_gate.py`  
**Interpreter:** `.venv/Scripts/python.exe` (Python 3.10)  
**Execution Status:** **35 PASSED, 0 FAILED** (100% Pass Rate)  

---

## 1. Executive Summary

Following the remediation of Round 2 release blockers (IMG-01 alien acceptance, Bell Pepper taxonomy disambiguation, rice aspect-ratio geometry calculation, and unverified diagnosis contract leakage), the test suite was expanded from 26 test cases to **35 comprehensive test cases**.

All 35 tests were executed against real model checkpoints (`Model tong`, `Coffee`, `Black_Pepper`, `Rice`, `Tomato`, `Maize`) and simulated API traffic.

```
============================================================
                   TEST EXECUTION SUMMARY
============================================================
Total Test Cases:       35
Passed:                 35
Failed:                 0
Skipped:                0
Pass Rate:              100.0%
Execution Time:         ~24.1s
Max RSS Memory:         1,376 MB (within 2.8 GB budget)
============================================================
```

---

## 2. Test Suite Classification

The 35 tests are categorized into three operational tiers:

```
[ Tier 1: Real Model Inference ]  ───> 12 Tests (PyTorch, ViT, ConvNeXt)
[ Tier 2: End-to-End API / HTTP ] ───> 10 Tests (FastAPI TestClient, Quota, Headers)
[ Tier 3: Verification & Invariants] ─> 13 Tests (Gate Logic, Geometry, Contracts)
```

---

## 3. Comprehensive Test Inventory (35/35)

| ID | Test Case Function | Category | Tested Component | Expected Outcome | Result |
| :---: | :--- | :--- | :--- | :--- | :---: |
| **01** | `test_case_01_no_crop_selected` | Invariant | Crop Scope Gate | `CROP_UNCONFIRMED`, Stop Before Infer | **PASS** |
| **02** | `test_case_02_crop_coffee` | Real Model | Coffee Specialist Routing | Unverified Species Safe Return | **PASS** |
| **03** | `test_case_03_crop_black_pepper` | Real Model | Black Pepper Specialist | Unverified Species Safe Return | **PASS** |
| **04** | `test_case_04_crop_rice` | Real Model | Rice Specialist Routing | Unverified Species Safe Return | **PASS** |
| **05** | `test_case_05_crop_maize` | Real Model | Maize Specialist Routing | Positively Verified Diagnosis | **PASS** |
| **06** | `test_case_06_crop_tomato` | Real Model | Tomato Specialist Routing | Positively Verified Diagnosis | **PASS** |
| **07** | `test_case_07_crop_durian_placeholder` | Unit | Registry Routing | Reject as Unsupported Crop | **PASS** |
| **08** | `test_case_08_crop_chili_routing` | Unit | Registry Routing | Reject Fallback to Model tong | **PASS** |
| **09** | `test_case_09_bell_pepper_masking` | Real Model | Model tong ViT Masking | 2 Logits Unmasked, 36 Masked | **PASS** |
| **10** | `test_case_10_bell_pepper_ood` | Real Model | ViT Softmax Masking | OOD Rejection on Low Probability | **PASS** |
| **11** | `test_case_11_user_selection_precedence`| Invariant | Crop Scope Gate | User Selection Strictly Respected | **PASS** |
| **12** | `test_case_12_non_leaf_rejection` | Real Model | Leaf Quality Gate | Reject Non-leaf Before Crop Gate | **PASS** |
| **13** | `test_case_13_crop_registry_table` | Unit | Registry Audit | 14 Registered Crops Exact Mapping | **PASS** |
| **14** | `test_case_14_no_fallback_to_model_tong`| Invariant | Routing Manager | Zero Silent Fallback to Model tong | **PASS** |
| **15** | `test_case_15_end_to_end_api_client` | API / HTTP | FastAPI TestClient | Valid Payload Contract Format | **PASS** |
| **16** | `test_case_16_state_machine_transition` | Unit | Pipeline States | Strict Linear State Transitions | **PASS** |
| **17** | `test_case_17_memory_lifecycle` | Real Model | ModelLifecycleManager | Eviction Under 2.8 GB Limit | **PASS** |
| **18** | `test_case_18_concurrency_isolation` | Integration| Inference Engine | Multi-thread Isolated Execution | **PASS** |
| **19** | `test_case_19_alien_crop_detection` | Real Model | Model tong Alien Filter | Reject Alien PlantVillage Leaf | **PASS** |
| **20** | `test_case_20_release_guard_interception`| Real Model | Release Guard Filter | Catch Cross-crop Mismatch | **PASS** |
| **21** | `test_case_21_quota_preservation_mismatch`| API / HTTP | Quota Manager | Zero Quota Deduction on Mismatch | **PASS** |
| **22** | `test_case_22_unsupported_crop_error` | API / HTTP | Error Contract | Informative 422/200 Structured Msg| **PASS** |
| **23** | `test_case_23_bell_pepper_alias_resolv`| Unit | Registry Aliases | Resolve "Ớt chuông", "capsicum" | **PASS** |
| **24** | `test_case_24_coffee_alias_resolv` | Unit | Registry Aliases | Resolve "cà phê", "cafe", "coffea"| **PASS** |
| **25** | `test_case_25_rice_alias_resolv` | Unit | Registry Aliases | Resolve "lúa", "gạo", "oryza" | **PASS** |
| **26** | `test_case_26_black_pepper_alias_resolv`| Unit | Registry Aliases | Resolve "tiêu", "hồ tiêu", "piper"| **PASS** |
| **27** | `test_case_27_img01_remediation` | Real Model | Model tong Alien Filter | Intercept Coffee/Potato Cross-crop | **PASS** |
| **28** | `test_case_28_black_pepper_disambiguation`| Real Model| Model tong Alien Filter | Intercept Bell Pepper as Piper | **PASS** |
| **29** | `test_case_29_rice_morphology_leaf_geom`| Algorithm | Leaf Geometry Verifier | Segment Leaf Region, Pass Square | **PASS** |
| **30** | `test_case_30_rice_morphology_rotation` | Algorithm | Leaf Geometry Verifier | Pass $45^\circ$, $90^\circ$, Landscape | **PASS** |
| **31** | `test_case_31_is_verified_false_contract`| Invariant | API Contract | `is_verified=F` $\implies$ `disease=None`| **PASS** |
| **32** | `test_case_32_no_rec_on_unverified` | Contract | Treatment Guard | Recommendations List Strictly Empty | **PASS** |
| **33** | `test_case_33_zero_quota_on_unverified` | API / HTTP | Quota Guard | Zero Quota on Unverified Endpoints | **PASS** |
| **34** | `test_case_34_all_diagnosis_endpoints` | API / HTTP | Endpoint Parity | All Public Endpoints Respect Guard | **PASS** |
| **35** | `test_case_35_frontend_unverified_ui` | Frontend | State Contract | UI Card Suppressed, Warning Shown | **PASS** |

---

## 4. In-Depth Analysis of Round 2 Remediations (Tests 27–35)

### Test 27: IMG-01 Remediated (Alien PlantVillage Potato Interception)
- **Input**: `test_leaf.jpg` (evaluated as Potato by Model tong at 98.37%).
- **Crop Selected**: `coffee`.
- **Pre-remediation behavior**: Engine forwarded to `models/Coffee` (ConvNeXt), predicting Red Spider Mite (63.08%) with `quota_deducted: true`.
- **Remediated behavior**: Model tong detected Potato $\ge 50\%$. The alien filter triggered immediately before specialist execution, returning:
  - `status`: `CROP_MISMATCH_SUSPECTED`
  - `is_verified`: `false`
  - `quota_deducted`: `false`
  - `disease_id`: `null`
- **Result**: **PASS**.

### Test 28: Black Pepper Ground-Truth Disambiguation
- **Input**: `test_fixtures_colab/bell_pepper_healthy.jpg`.
- **Crop Selected**: `black_pepper`.
- **Pre-remediation behavior**: System treated `pepper_healthy.jpg` as Black Pepper, falsely accepting a Solanaceae crop in a Piperaceae pipeline.
- **Remediated behavior**: Model tong alien filter identified Bell Pepper probability at 96.88%. The engine halted with `CROP_MISMATCH_SUSPECTED` stating: *"Nghi vấn ảnh là lá Ớt chuông, không phải Hồ tiêu"*.
- **Result**: **PASS**.

### Tests 29 & 30: Rice Morphology Leaf Geometry Robustness
- **Problem**: Canvas aspect ratio checked image dimensions (`img.size`), failing valid rice photos uploaded in square 1:1 camera crops.
- **Remediated Implementation**: `_extract_leaf_geometry()` in `gari_crop_registry.py` applies Excess Green Index (ExG) thresholding and PCA central moments on segmented leaf contours.
- **Verification Matrix**:
  - Square $512 \times 512$: PASS
  - Landscape $800 \times 400$: PASS
  - Rotated $45^\circ$: PASS
  - Rotated $90^\circ$: PASS
  - Macro close-up: PASS (safely marks morphology ambiguous, falls back to unverified species without false rejection)
- **Result**: **PASS**.

### Tests 31–35: API Contract & Safety Invariant Enforcement
- **Invariant**: `is_verified: false` can **NEVER** expose actionable diagnosis or deduct user quota.
- **Endpoints Verified**:
  - `POST /api/plant/diagnose`: Quota unchanged, `disease_id: null`, `recommendations: []`.
  - `POST /api/predict`: Quota unchanged, `disease_id: null`, `recommendations: []`.
  - `POST /predict`: Quota unchanged, `disease_id: null`, `recommendations: []`.
- **Result**: **PASS**.

---

## 5. Conclusion

The regression suite confirms that all known false-acceptance paths for specialist models have been intercepted. Unverified species are protected by strict schema invariants, zero quota deduction, and treatment suppression.
