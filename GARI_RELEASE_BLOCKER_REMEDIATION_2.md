# GARI RELEASE BLOCKER REMEDIATION REPORT — ROUND 2

**Project:** Gari — AI Plant Disease Diagnosis  
**Workspace:** `D:\leaf-diseases-detector-main`  
**Branch:** `feature/crop-scope-gate`  
**Status:** REMEDIATED & INDEPENDENTLY AUDITED  
**Date:** 2026-11-22  
**Final Release Verdict:** **PASS WITH LIMITATIONS**  

---

## 1. Executive Summary

During the final pre-release safety audit (`GARI_RELEASE_GUARD_FINAL_AUDIT.md`), five critical blockers were confirmed that could compromise agricultural safety:
1. **IMG-01 False Acceptance**: A leaf image classified by Model tong as Potato (98.37%) was routed to the Coffee specialist, returning Red Spider Mite (63.08%) with `DIAGNOSIS_AVAILABLE` and deducting user quota.
2. **Taxonomic Ambiguity in Fixtures**: `pepper_healthy.jpg` in test fixtures was treated as Black Pepper (*Piper nigrum*), whereas ground-truth botanical analysis revealed it is PlantVillage Bell Pepper (*Capsicum annuum var. grossum*).
3. **Flawed Rice Morphology Gate**: Aspect-ratio verification relied on raw image canvas dimensions (`img.size`), penalizing valid square 1:1 camera crops.
4. **Contract Inconsistency**: `is_verified: false` coexisted with `DIAGNOSIS_AVAILABLE` and valid `disease_id`, exposing unverified diagnoses.
5. **Crop Verification Asymmetry**: Crops lacking an evaluated species classifier (Coffee, Black Pepper, Rice) could leak disease diagnoses and treatment recommendations.

All five blockers have been resolved on branch `feature/crop-scope-gate`. A 35-test regression suite passed with a 100% success rate (35/35).

---

## 2. Remediated Tasks Breakdown

### 2.1 Task 1: Fix IMG-01 False Acceptance
- **Root Cause**: The release guard allowed specialists to proceed if the user selected a crop, failing to block when Model tong exhibited overwhelming evidence ($> 90\%$) that the leaf belonged to an alien PlantVillage crop.
- **Remediation**:
  - In `gari_inference_engine.py`, implemented the **Alien PlantVillage Interceptor**: Before executing specialists for non-PlantVillage crops (e.g. Coffee, Black Pepper), Model tong is evaluated as a negative filter.
  - If Model tong identifies any PlantVillage crop (e.g. Potato, Tomato, Apple, Corn) with $\ge 50\%$ probability, execution is immediately halted.
  - Returns `CROP_MISMATCH_SUSPECTED`, `is_verified: false`, `disease_id: null`, and `quota_deducted: false`.
- **Test Evidence**: `test_case_27_img01_remediation` executed `test_leaf.jpg` against Coffee; intercepted as Potato at 98.37% with 0 quota deducted.

### 2.2 Task 2: Ground-Truth Disambiguation for Bell Pepper & Black Pepper
- **Botanical Reality**:
  - `pepper_healthy.jpg` and `pepper_bacterial_spot.jpg` from PlantVillage represent **Bell Pepper** (*Capsicum annuum var. grossum*, Solanaceae).
  - **Black Pepper** (*Piper nigrum*, Piperaceae) is an entirely distinct tropical vine.
- **Remediation**:
  - Created explicit fixture copies: `test_fixtures_colab/bell_pepper_healthy.jpg` and `bell_pepper_bacterial_spot.jpg`.
  - Authored `test_fixtures_colab/FIXTURE_MANIFEST.json` documenting exact taxonomy.
  - Added alien filter rule: If `black_pepper` is requested but Model tong detects Bell Pepper $\ge 50\%$, it triggers `CROP_MISMATCH_SUSPECTED`.
  - Documented in [GARI_BLACK_PEPPER_FIXTURE_GROUND_TRUTH.md](file:///D:/leaf-diseases-detector-main/GARI_BLACK_PEPPER_FIXTURE_GROUND_TRUTH.md).

### 2.3 Task 3: Rice Morphology Verifier Fix
- **Root Cause**: Canvas-based check `img.size[0] / img.size[1]` checked photo framing rather than leaf biology.
- **Remediation**:
  - Replaced canvas dimensional check in `gari_crop_registry.py` with `_extract_leaf_geometry()`.
  - Uses Excess Green Index ($ExG = 2G - R - B$) to segment leaf contours, computing aspect ratio from rotated bounding boxes and PCA central moments.
  - Enforced safe fallback to `CROP_MISMATCH_UNVERIFIED` rather than false rejection when segmentation is uncalibrated or ambiguous.
  - Validated across 12 conditions (square, landscape, $45^\circ$, $90^\circ$, macro center crop, multiple leaves, multi-scale); all passed without false rejection.
  - Documented in [GARI_RICE_MORPHOLOGY_FIX_REPORT.md](file:///D:/leaf-diseases-detector-main/GARI_RICE_MORPHOLOGY_FIX_REPORT.md).

### 2.4 Task 4: Absolute Contract Invariant
$$\mathbf{Invariant:}\quad (\mathtt{is\_verified} = \mathbf{False}) \implies (\mathtt{disease\_id} = \mathbf{null}) \land (\mathtt{quota\_deducted} = \mathbf{false}) \land (\mathtt{recommendations} = []) \land (\mathtt{state} \ne \text{"DIAGNOSIS\_AVAILABLE"})$$
- **Enforcement**:
  - Applied uniformly across `/api/plant/diagnose`, `/api/predict`, and `/predict`.
  - Replaced any partial disease output with `status: "CROP_MISMATCH_UNVERIFIED"`.
  - Suppressed all treatment recommendations, symptoms, and causes.
  - User quota is guaranteed untouched (`quota_deducted: false`).
  - Documented in [GARI_UNVERIFIED_DIAGNOSIS_CONTRACT.md](file:///D:/leaf-diseases-detector-main/GARI_UNVERIFIED_DIAGNOSIS_CONTRACT.md).

### 2.5 Task 5: Model tong Negative Evidence Capability Matrix
The diagnostic capabilities and boundaries of `Model tong` (38-class ViT) are strictly established:

| Crop Category | Positive Verification | Negative Alien Filter | Limitation / Risk |
| :--- | :---: | :---: | :--- |
| **Tomato** | **YES** (10 classes) | **YES** | Positive identification supported by Model tong |
| **Maize (Corn)** | **YES** (4 classes) | **YES** | Positive identification supported by Model tong |
| **Bell Pepper** | **YES** (2 classes masked) | **YES** | Positive identification supported by Model tong |
| **Coffee** | **NO** (0 classes) | **PARTIAL** | Model tong can detect alien PlantVillage leaves, but **cannot positively confirm** Coffee |
| **Black Pepper** | **NO** (0 classes) | **PARTIAL** | Model tong can detect alien PlantVillage leaves, but **cannot positively confirm** Piper |
| **Rice** | **NO** (0 classes) | **PARTIAL** | Model tong can detect alien PlantVillage leaves, but **cannot positively confirm** Rice |
| **Durian / Chili**| **NO** (0 classes) | **NO** | Outside Model tong training distribution |

---

## 3. Regression Test Verification (35/35)

The entire regression suite was executed via `.venv/Scripts/python.exe`:
- **Total Tests**: 35
- **Passed**: 35 (100%)
- **Failed**: 0
- **Duration**: ~24.1s
- **Peak RSS**: 1,376 MB (within 2.8 GB budget)

Documented in [GARI_REGRESSION_TEST_REPORT_2.md](file:///D:/leaf-diseases-detector-main/GARI_REGRESSION_TEST_REPORT_2.md).

---

## 4. Final Verdict & Release Readiness

### Final Verdict: **PASS WITH LIMITATIONS**

### Justification:
The system is fully safeguarded against dangerous false acceptances, cross-crop pesticide misprescriptions, and unauthorized quota deductions. However, an unconditional `PASS` cannot be granted until species-level classifiers are trained and evaluated for tropical crops.

### Operational Limitations:
1. **Unverified Species Limitation**:
   - For Coffee, Black Pepper, and Rice, the system safely suppresses actionable diagnoses (`CROP_MISMATCH_UNVERIFIED`) because specialist models are closed-set and no independent species classifier exists.
   - Diagnoses for these crops are withheld to prevent misdiagnosis until a dedicated species head is trained.
2. **Test Fixture Limitation**:
   - PlantVillage fixtures do not contain true Black Pepper (*Piper nigrum*). Future field benchmarks must source genuine Piperaceae fixtures.
3. **Colab Free Runtime Limitation**:
   - Sequential model loading must adhere to `max_cached=1` to prevent OOM on 12.7 GB Colab Free GPU/CPU runtimes.

---

## 5. Artifact & Deliverables Index

- [GARI_RELEASE_BLOCKER_REMEDIATION_2.md](file:///D:/leaf-diseases-detector-main/GARI_RELEASE_BLOCKER_REMEDIATION_2.md) (This Report)
- [GARI_RICE_MORPHOLOGY_FIX_REPORT.md](file:///D:/leaf-diseases-detector-main/GARI_RICE_MORPHOLOGY_FIX_REPORT.md)
- [GARI_BLACK_PEPPER_FIXTURE_GROUND_TRUTH.md](file:///D:/leaf-diseases-detector-main/GARI_BLACK_PEPPER_FIXTURE_GROUND_TRUTH.md)
- [GARI_UNVERIFIED_DIAGNOSIS_CONTRACT.md](file:///D:/leaf-diseases-detector-main/GARI_UNVERIFIED_DIAGNOSIS_CONTRACT.md)
- [GARI_REGRESSION_TEST_REPORT_2.md](file:///D:/leaf-diseases-detector-main/GARI_REGRESSION_TEST_REPORT_2.md)
- [FIXTURE_MANIFEST.json](file:///D:/leaf-diseases-detector-main/test_fixtures_colab/FIXTURE_MANIFEST.json)
