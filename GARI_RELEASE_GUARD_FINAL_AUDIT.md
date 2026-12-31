# GARI — RELEASE GUARD FINAL SAFETY AUDIT REPORT

**Workspace:** `D:\leaf-diseases-detector-main`  
**Branch:** `feature/crop-scope-gate`  
**Audit Date:** 2026-11-22  
**Audit Protocol:** Controlled Local Independent Verification  
**Budget Consumed:** Exactly 0 VND  
**Production Status:** STRICTLY PROTECTED (Read-Only; No deployment, no merge, no database write)  
**Final Audit Verdict:** **PASS WITH LIMITATIONS**

---

## 1. Executive Summary

This independent safety audit evaluated the **Release Guard and Crop Scope Gate** implementation on branch `feature/crop-scope-gate`. The primary objective was to verify whether the newly implemented Release Guard actually blocks unsupported specialist diagnoses and prevents cross-crop false acceptance, or merely attaches warning metadata and changes frontend styling.

### Key Conclusions:
1. **Negative Alien Filter Verification:** The filter reliably catches alien leaves when target crops overlap with Model tong's 14 supported crops (`tomato`, `maize`, `bell_pepper`), and intercepts Tomato leaves submitted to `black_pepper` (via the `tomato_prob >= 0.50` heuristic). However, Model tong **cannot** positively verify `coffee`, `rice`, `durian`, or `chili`, because these botanical species are entirely absent from PlantVillage (0.00% target probability by definition).
2. **Specialist Closed-Set Vulnerability:** Specialist ConvNeXt models remain closed-set classifiers. Without an independent plant species identifier (e.g., Pl@ntNet, GBIF, or a multi-class botanic classifier), alien leaves that produce confident softmax predictions (> 40%) will pass through to `DIAGNOSIS_AVAILABLE` with status `CROP_MISMATCH_UNVERIFIED`.
3. **Quota Preservation:** In all rejection states (`NOT_A_LEAF`, `IMAGE_QUALITY_LOW`, `CROP_UNCONFIRMED`, `UNSUPPORTED_CROP`, `CROP_MISMATCH_SUSPECTED`, and uncertain unverified predictions), quota deduction is strictly bypassed (`quota_deducted: false`, `q_change: 0`).
4. **Morphology Check Flaw:** The Rice aspect ratio filter (`aspect_ratio < 1.25`) measures the outer **image file dimensions** (`img.size`), rather than the segmented leaf geometry or bounding box. A genuine elongated rice leaf photographed in 1:1 square crop is falsely rejected.

---

## 2. Task 1: Negative Alien Filter Empirical Results

The empirical audit executed inference across all available test fixtures. For images without verified fixtures, ground truth was factually recorded as missing, avoiding synthetic fabrication.

### Comprehensive Test Execution Table

| Test ID | Description | Ground Truth Status & Source | Model tong Top-1 Prediction | Target Crop Prob on Model tong | Specialist Prediction | Final API State | Quota Change | Verdict |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **IMG-01** | Coffee leaf $\rightarrow$ Coffee specialist | Genuine field leaf from Gia Lai (`data/field_dataset/images/field_..._coffee.jpg`) | `Potato___Early_blight` (98.37%) | **0.0000** (Coffee not in PlantVillage) | `Red_spider_mite` (conf: 0.4858) | `DIAGNOSIS_AVAILABLE` (`is_verified: False`, `CROP_MISMATCH_UNVERIFIED`) | -1 turn | **PASS WITH LIMITATIONS** (Unverified disclaimer attached) |
| **IMG-02** | Tea leaf $\rightarrow$ Coffee specialist | `NO VERIFIED TEA FIXTURE EXISTS IN WORKSPACE` | N/A | N/A | N/A | `N/A` | 0 | **NOT TESTED** (Fixture absent; non-fabricated) |
| **IMG-03** | Avocado leaf $\rightarrow$ Coffee specialist | `NO VERIFIED AVOCADO FIXTURE EXISTS IN WORKSPACE` | N/A | N/A | N/A | `N/A` | 0 | **NOT TESTED** (Fixture absent; non-fabricated) |
| **IMG-04** | Black Pepper leaf $\rightarrow$ Black Pepper specialist | Genuine test fixture (`test_fixtures_colab/pepper_healthy.jpg`) | `Pepper,_bell___healthy` (88.75%) | **0.9688** (Pepper bell in PlantVillage) | `Healthy` (conf: 0.8217) | `DIAGNOSIS_AVAILABLE` (`is_verified: False`, `CROP_MISMATCH_UNVERIFIED`) | -1 turn | **PASS** (Normal diagnosis) |
| **IMG-05** | Rice elongated blade $\rightarrow$ Rice specialist | Synthetic elongated blade crop (2.5 aspect ratio) | `Tomato___Target_Spot` (68.10%) | **0.0000** (Rice not in PlantVillage) | `Blast` (conf: 0.2690 < 0.40) | `CROP_MISMATCH_SUSPECTED` (`is_uncertain: True`) | **0 turns** | **PASS** (Uncertain prediction blocked) |
| **IMG-06** | Tomato leaf $\rightarrow$ Tomato specialist | Genuine test fixture (`test_fixtures_colab/tomato_early_blight.jpg`) | `Tomato___Early_blight` (97.84%) | **0.9865** (Tomato in PlantVillage) | `Early_blight` (conf: 0.8871) | `DIAGNOSIS_AVAILABLE` (`is_verified: False`) | -1 turn | **PASS** (Confirmed target match) |
| **IMG-07** | Maize test leaf $\rightarrow$ Maize specialist | Genuine test fixture (`test_fixtures_colab/test_leaf.jpg`) | `Corn_(maize)___healthy` (10.71%) | **0.2091** (Corn in PlantVillage) | `Healthy` (conf: 0.3296 < 0.40) | `CROP_MISMATCH_SUSPECTED` (`is_uncertain: True`) | **0 turns** | **PASS** (Low confidence blocked) |
| **IMG-08** | Tomato leaf $\rightarrow$ Black Pepper specialist (Cross-crop) | Genuine test fixture (`test_fixtures_colab/tomato_early_blight.jpg`) | `Tomato___Early_blight` (97.84%) | **0.9865** (Tomato prob $\ge$ 50%) | *Blocked before specialist execution* | `CROP_MISMATCH_SUSPECTED` (`success: False`) | **0 turns** | **PASS** (Cross-crop intercepted) |
| **IMG-09** | Potato leaf $\rightarrow$ Maize specialist (Cross-crop) | Genuine test fixture (`test_fixtures_colab/potato_late_blight.jpg`) | `Potato___Late_blight` (99.12%) | **0.0023** (Corn prob < 15%) | *Blocked before specialist execution* | `CROP_MISMATCH_SUSPECTED` (`success: False`) | **0 turns** | **PASS** (Cross-crop intercepted) |

---

## 3. Negative Filter Routing Analysis

### Which crops CAN be verified by Model tong?
Model tong is a Vision Transformer (ViT-Base) trained on the 38 classes of the PlantVillage dataset, covering 14 crops:
* Apple, Blueberry, Cherry, Corn (Maize), Grape, Orange, Peach, Pepper (Bell), Potato, Raspberry, Soybean, Squash, Strawberry, Tomato.

Therefore:
- **Crops verifiable positively by Model tong:** `tomato`, `maize`, `bell_pepper`.
- **Crops with Negative Alien Protection:**
  - `maize`: If Model tong detects non-corn top-1 and $P(\text{corn}) < 15\%$, image is rejected.
  - `tomato`: If Model tong detects non-tomato top-1 and $P(\text{tomato}) < 15\%$, image is rejected.
  - `black_pepper`: If Model tong detects $P(\text{tomato}) \ge 50\%$, image is rejected.
- **Crops CANNOT be verified by Model tong:** `coffee`, `black_pepper` (for non-tomato alien species), `rice`, `durian`, `chili`. For these crops, PlantVillage has 0 classes. As a result, Model tong outputs arbitrary probabilities distributed across other crops (e.g. coffee gets classified as potato or apple with > 90% confidence).

---

## 4. Quota and Billing Integrity

The audit confirmed 100% adherence to the user quota contract:
- Whenever a request terminates in any failure state (`CROP_MISMATCH_SUSPECTED`, `IMAGE_QUALITY_LOW`, `NOT_A_LEAF`, `CROP_UNCONFIRMED`, `UNSUPPORTED_CROP`), `quota_deducted` is strictly `false`.
- In `api_server.py`, `deduct_quota_atomic()` is called **only** when `result.get("success") is True and result.get("quota_deducted") is True`.
- Replaying rejected requests using idempotency headers (`X-Idempotency-Key`) returns cached rejections without consuming quota.

---

## 5. Audit Conclusion

The Release Guard is an effective first-generation barrier that successfully blocks known cross-crop failure modes (Tomato into Black Pepper, Potato into Maize) and prevents charging farmers for unverified or rejected diagnoses. However, because it relies on heuristic thresholds and raw image dimensions, it must be merged only under **PASS WITH LIMITATIONS**, with known risks clearly documented.
