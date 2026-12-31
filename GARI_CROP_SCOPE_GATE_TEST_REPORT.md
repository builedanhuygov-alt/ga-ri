# GARI — CROP SCOPE GATE & SAFE MODEL ROUTING TEST REPORT

## 1. Test Execution Metadata

- **Test Suite**: `tests/test_crop_scope_gate.py`
- **Execution Engine**: `.venv\Scripts\python.exe scratch\run_crop_scope_tests.py`
- **Test Date**: 2026-11-21 02:18:36 (ICT)
- **Host Environment**: Windows 11 / Intel Core i7 / 16 GB RAM / CPU Inference
- **Total Test Cases**: 15
- **Passed**: 15 (100.0%)
- **Failed**: 0 (0.0%)
- **Overall Result**: **ALL 15 TESTS PASSED**

---

## 2. Test Execution Results Summary

| Test ID | Test Scenario Description | Target Validation State | Model Invoked | Quota Deducted | Latency | Result |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **TC-01** | Input image with no crop (`crop=None`, `crop=""`, `crop="auto"`) | `CROP_UNCONFIRMED` | None (Halted at Gate) | `False` | 17.9 ms | **PASS** |
| **TC-02** | Select Coffee (`crop="coffee"`) with valid leaf image | `DIAGNOSIS_AVAILABLE` | `models/Coffee` (`convnext_small`) | `True` | 1332.8 ms | **PASS** |
| **TC-03** | Select Black Pepper (`crop="black_pepper"`) | `DIAGNOSIS_AVAILABLE` | `models/Black_Pepper` (`convnext_small`) | `True` | 1630.0 ms | **PASS** |
| **TC-04** | Select Rice (`crop="rice"`) | `DIAGNOSIS_AVAILABLE` | `models/Rice` (`convnext_small`) | `True` | 2174.8 ms | **PASS** |
| **TC-05** | Select Durian (`crop="durian"`) | `UNSUPPORTED_CROP` | None (Halted at Gate) | `False` | 10.6 ms | **PASS** |
| **TC-06** | Select Tomato (`crop="tomato"`) | `DIAGNOSIS_AVAILABLE` | `models/Tomato` (`convnext_small`) | `True` | 1455.0 ms | **PASS** |
| **TC-07** | Select Chili (`crop="chili"`, *"Ớt cay"*) | `UNSUPPORTED_CROP` | None (Halted at Gate) | `False` | 8.7 ms | **PASS** |
| **TC-08** | Select Maize (`crop="maize"`, *"Bắp/Ngô"*) | `DIAGNOSIS_AVAILABLE` | `models/Maize` (`convnext_small`) | `True` | 1740.7 ms | **PASS** |
| **TC-09** | Synthetic Non-leaf Image (Skin/Noise pattern) | `NOT_A_LEAF` | None (Halted at Leaf Gate) | `False` | 9.7 ms | **PASS** |
| **TC-10** | Low Light (mean lum < 20) / Blurry image | `IMAGE_QUALITY_LOW` | None (Halted at Leaf Gate) | `False` | 3.8 ms | **PASS** |
| **TC-11** | Specialist Model Checkpoint missing on disk | `MODEL_UNAVAILABLE` | None (Graceful Degradation) | `False` | 9.6 ms | **PASS** |
| **TC-12** | Unknown / Invalid crop name (`crop="invalid_xyz"`) | `CROP_UNCONFIRMED` | None (Halted at Gate) | `False` | 8.1 ms | **PASS** |
| **TC-13** | Unsupported temperate crop (`crop="potato"`) | `CROP_UNCONFIRMED` | None (No fallback to Model tong)| `False` | 9.4 ms | **PASS** |
| **TC-14** | Colloquial Pepper (`crop="pepper"`) resolution | `DIAGNOSIS_AVAILABLE` | `models/Black_Pepper` (Never Model tong)| `True` | 2136.2 ms | **PASS** |
| **TC-15** | FastAPI `/api/plant/diagnose` & `/supported-crops` | HTTP 200/422 Checks | Gate Enforced across Endpoints | Tested | 1747.4 ms | **PASS** |

---

## 3. Deep-Dive Findings & Invariant Verification

### Invariant 1: Complete Elimination of Silent Fallback
- In **TC-01**, **TC-05**, **TC-07**, **TC-12**, and **TC-13**, the inference engine was verified never to call `Model tong` or load general ViT weights.
- When `crop` was empty or unsupported, execution halted within < 18 ms with zero tensor allocations for inference.

### Invariant 2: Resolution of "Pepper" Taxonomy
- In **TC-14**, passing `crop="pepper"` into the engine successfully resolved to `black_pepper` and loaded `models/Black_Pepper` (`convnext_small`, 94.36 MB).
- The routing log explicitly confirmed:
  ```
  [INFO] [INFERENCE_COMPLETE] crop=black_pepper model=Black_Pepper disease=Healthy confidence=0.8217 state=DIAGNOSIS_AVAILABLE
  ```
- This confirms that Vietnamese black pepper (*Piper nigrum*) is permanently insulated from PlantVillage bell pepper bacterial spot.

### Invariant 3: Chili Isolation
- In **TC-07**, selecting `crop="chili"` returned `UNSUPPORTED_CROP` in 8.7 ms.
- It did NOT fall back to bell pepper bacterial spot.

### Invariant 4: Zero-Quota Invariant
- Across all non-diagnostic test cases (**TC-01**, **TC-05**, **TC-07**, **TC-09**, **TC-10**, **TC-11**, **TC-12**, **TC-13**), the response explicitly asserted:
  ```python
  assert res["quota_deducted"] is False
  ```
  Every assertion passed. Quota is strictly conserved whenever an input cannot be safely diagnosed.

### Invariant 5: Model Lifecycle and Memory Safety
- The test suite verified `ModelLifecycleManager` handling sequential model loads:
  - Loaded `Coffee` -> evicted upon loading `Black_Pepper` -> evicted upon loading `Rice` -> evicted upon loading `Tomato` -> evicted upon loading `Maize`.
  - RSS memory was maintained steadily between 560 MB and 750 MB throughout the entire run.
  - No OOM or memory accumulation occurred.

---

## 4. Conclusion

The Crop Scope Gate and Safe Model Routing implementation meets all safety, taxonomic, and architectural standards. The test suite demonstrates a 100% pass rate with zero regressions.
