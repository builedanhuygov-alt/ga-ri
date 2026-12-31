# GARI — DATA LEAKAGE VERIFICATION & AUDIT FRAMEWORK

**Status:**
- **LEAKAGE DETECTOR IMPLEMENTATION:** `PASS`
- **FIELD DATASET EMPIRICAL AUDIT:** `HOLD (0 images available / Dataset not collected)`

---

## 1. Executive Summary & Objective

In agricultural computer vision, data leakage is one of the primary drivers of inflated laboratory accuracy that collapses upon field deployment. When multiple images from the same physical leaf specimen, plant, branch, or collection session are split arbitrarily across training, calibration, and test sets, models memorize idiosyncratic background signatures, lighting conditions, and specimen surface patterns rather than genuine pathological lesions.

This document verifies the implementation of the data leakage auditing framework in [research/field_benchmark/analysis/leakage_detector.py](file:///d:/leaf-diseases-detector-main/research/field_benchmark/analysis/leakage_detector.py) and details the protocols established to audit future field datasets prior to benchmark execution.

---

## 2. Leakage Detector Architecture & Audit Capabilities

The detector implements multi-level isolation checks across metadata attributes and perceptual signatures:

```mermaid
flowchart TD
    A["Raw Field Dataset (Images + Manifest)"] --> B{"Dataset Empty?"}
    B -- Yes --> C["Flag: EMPTY_DATASET (Halt with Warning)"]
    B -- No --> D["Audit 1: Metadata Completeness Check"]
    D --> E["Audit 2: Specimen ID Overlap Check (Cross-Split)"]
    D --> F["Audit 3: Session & Location Spatiotemporal Overlap"]
    D --> G["Audit 4: Exact Duplicate Hash Check (SHA-256)"]
    D --> H["Audit 5: Perceptual Duplicate Screening (64-bit dHash)"]
    H --> I{"dHash Hamming Distance <= 10?"}
    I -- Yes --> J["Flag: requires_human_pathologist_review (Advisory Only)"]
    I -- No --> K["Perceptually Distinct"]
    C & E & F & G & J --> L["Compile Comprehensive Leakage Audit Report"]
```

### 2.1 Metadata Hierarchy & Independence Verification
To guarantee zero informational leakage between splits (train, validation, field benchmark test), the audit enforces 3 orthogonal clustering keys:
1. **`specimen_id` (Physical Leaf/Plant Level):**
   - Every physical leaf or plant tagged during collection receives a unique persistent identifier.
   - The detector computes the set intersection:
     $$\mathcal{I}_{\text{specimen}} = \mathcal{S}_{\text{train}} \cap \mathcal{S}_{\text{test}}$$
   - Any non-empty intersection ($\mathcal{I} \neq \emptyset$) immediately raises a critical leakage violation.
2. **`collection_session_id` (Temporal Level):**
   - Captures time-of-day, meteorological conditions, ambient illumination, and equipment setup.
   - Detects whether identical collection sessions are spread across splits.
3. **`collection_location_id` (Spatial / Orchard Level):**
   - Tracks GPS coordinates and orchard plots. Ensures evaluation measures out-of-distribution geographical generalization.

### 2.2 Exact Duplicate Detection (SHA-256)
- The detector computes full 256-bit cryptographic digests of raw image payloads.
- Any bit-identical image appearing under different filenames or in different splits is captured, quarantined, and reported.

### 2.3 Perceptual Duplicate Screening via Difference Hash (dHash)
Agricultural images often feature consecutive shutter clicks of the same infected leaf taken seconds apart with minor camera wobble:
- **Algorithm:** 64-bit gradient difference hash (`dHash`):
  1. Grayscale conversion.
  2. Resizing to $9 \times 8$ pixels (72 pixels).
  3. Row-wise gradient comparison: $P[x, y] > P[x+1, y]$ producing 64 boolean bits.
  4. Calculation of pairwise Hamming distance between hash bitstrings.
- **Strict Advisory Boundary:**
  - Pairs with $\text{Hamming Distance} \le 10$ bits are flagged as **`perceptual_duplicate_candidate`**.
  - **No Automated Deletion:** The detector explicitly marks candidates with `requires_human_pathologist_review: True`. In plant pathology, two distinct leaves from the same plant can exhibit very similar symptom morphology. Automated deletion would introduce destructive bias; therefore, automated removal is strictly prohibited.

### 2.4 Missing Metadata Handling
- If a manifest record lacks critical tracking fields (`specimen_id`, `collection_location_id`, `collection_session_id`), the record is flagged in the audit report under `missing_metadata` and isolated from primary benchmark scoring.

---

## 3. Test Verification & Empirical Evidence

The leakage detection suite is verified through comprehensive automated unit tests in [research/field_benchmark/tests/test_duplicate_detection.py](file:///d:/leaf-diseases-detector-main/research/field_benchmark/tests/test_duplicate_detection.py):

| Test Case | Scenario Tested | Mock / Real | Expected Behavior | Observed Result | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `test_identical_image_detection` | Exact SHA-256 byte duplicates across splits | In-memory synthetic images | Flagged in `exact_duplicates` | 1 pair detected | **PASS** |
| `test_clean_dataset_no_leakage` | Distinct images, non-overlapping `specimen_id` | In-memory synthetic images | 0 duplicates, 0 overlap | Clean audit report | **PASS** |
| `test_specimen_id_cross_split_leakage` | Same `specimen_id` in train and test splits | Structured metadata records | Flagged in `specimen_overlaps` | Overlap detected | **PASS** |
| `test_empty_dataset_handling` | Empty directory or empty manifest list | Empty list `[]` | Flagged as `EMPTY_DATASET` | Clean empty summary | **PASS** |
| `test_perceptual_duplicate_candidate_screening` | Visually near-identical images ($\le 10$ bits) | In-memory pixel gradients | Flagged with advisory human review | 1 pair flagged | **PASS** |

Execution confirmed in test suite run:
```text
Ran 37 tests in 1.612s
OK
```

---

## 4. Current Field Dataset Status

While the detection and screening infrastructure is fully operational and verified, no actual field images have been collected or placed in `research/field_benchmark/data/`.

Therefore, the operational statuses are formally separated:
- **Leakage Detector Software:** `PASS`
- **Field Dataset Empirical Leakage:** `HOLD` (Pending field data collection)
