# GARI — DATA LEAKAGE PREVENTION & PARTITION ISOLATION SPECIFICATION
**Document Reference:** `GARI-LEAKAGE-PREVENTION-V1`  
**Audit Authority:** QA Architect & Senior ML Research Engineer  
**Code Implementation:** [leakage_detector.py](file:///d:/leaf-diseases-detector-main/research/field_benchmark/analysis/leakage_detector.py)  
**Automated Verification Suites:** [test_data_leakage.py](file:///d:/leaf-diseases-detector-main/research/field_benchmark/tests/test_data_leakage.py), [test_duplicate_detection.py](file:///d:/leaf-diseases-detector-main/research/field_benchmark/tests/test_duplicate_detection.py)

---

## 1. The Critical Threat of Data Leakage in Agricultural Vision

Data leakage occurs when information from outside the training partition enters the model evaluation process, leading to severely inflated performance metrics that collapse upon real-world deployment. In agricultural field benchmarks, naive random image-level splitting introduces massive subtle leakage:

```
Naive Random Splitting (LEAKAGE VULNERABILITY):
[Farm A, Tree 1, Photo 1] ===> Assigned to Train/Dev
[Farm A, Tree 1, Photo 2] ===> Assigned to Blind Test (LEAKAGE! Identical leaf, identical background)
[Farm A, Session 1, Photo 3] => Assigned to Blind Test (LEAKAGE! Identical weather, identical lighting)
```
When this occurs, the model merely memorizes the specific tree's background soil, specific leaf tears, or ambient lighting rather than learning generalizable pathogen manifestations.

---

## 2. Taxonomy of Agricultural Data Leakage

| Leakage Category | Mechanism | Consequence on Benchmark | Gari Prevention Rule |
| :--- | :--- | :--- | :--- |
| **L1. Image Duplicate Leakage** | Identical or near-identical image files appearing in both splits due to repeated uploads or re-encoding. | Inflated top-1 accuracy; zero-loss memorization. | **Zero Tolerance:** Checked via 64-char SHA-256 byte hashing and `image_id` cross-referencing. |
| **L2. Specimen Leakage** | Multiple angles or close-ups of the exact same individual plant (`specimen_id`) split across Dev and Test. | Model memorizes specific branch geometry and unique physical scuffs. | **Zero Tolerance:** All images of a given `specimen_id` must reside in exactly one partition. |
| **L3. Session / Temporal Leakage** | Photos captured during the same farm visit (`collection_session_id`) divided between Dev and Test. | Model exploits specific cloud cover, solar angle, or sensor calibration. | **Zero Tolerance:** `collection_session_id` is an atomic split unit. Never split across Dev and Blind Test. |
| **L4. Location / Farm Leakage** | Training on a specific orchard and testing on the same orchard. | Model learns soil hue, weed species, and trellis structure specific to that plot. | **Geographic Isolation:** Development and Blind Test sets must originate from distinct farms (`collection_location_id`). |

---

## 3. Standardized Group Partitioning Protocol

Partitions must be constructed using a hierarchical group-splitting algorithm:

```mermaid
flowchart TD
    RawData["Raw Field Dataset Ingest"] --> GroupLoc["Group by collection_location_id (Farms)"]
    GroupLoc --> DevOrchards["Development Farms (e.g. Farm 01, Farm 02)"]
    GroupLoc --> BlindOrchards["Blind Test Farms (e.g. Farm 03, Farm 04)"]
    
    DevOrchards --> GroupSessDev["Group by collection_session_id"]
    GroupSessDev --> DevSplit["Development Set (Exploration / Tuning)"]
    GroupSessDev --> ValSplit["Validation Set (Hyperparameters / Thresholds)"]
    
    BlindOrchards --> GroupSessBlind["Group by collection_session_id"]
    GroupSessBlind --> BlindTestSplit["Blind Test Set (Held-Out Benchmark)"]
```

### Partition Definitions
1. **Development Set ($\sim 60\%$):** Utilized for error analysis, initial exploratory data inspection, and qualitative debugging.
2. **Validation Set ($\sim 20\%$):** Utilized for setting selective prediction confidence rejection thresholds ($\tau$).
3. **Blind Test Set ($\sim 20\%$):** **Strictly isolated.** Held in encrypted or restricted storage; evaluated only during formal benchmark execution. Never used for threshold optimization, feature tuning, or model selection.

---

## 4. Automated Leakage Detection Engine

The `DataLeakageDetector` class executes four sequential audit gates prior to benchmark execution:

```python
# From research/field_benchmark/analysis/leakage_detector.py
detector = DataLeakageDetector(manifest_records)
report = detector.audit()

assert not report["has_duplicate_images"], "Duplicate images detected across dataset!"
assert not report["has_critical_leakage"], "Critical split cross-contamination detected!"
```

### Audit Report Structure
* `duplicate_image_ids`: List of collisions in image identifiers.
* `duplicate_hashes`: List of identical SHA-256 binary digests.
* `leaked_specimens_across_splits`: Set intersections of `specimen_id` between Development, Validation, and Blind Test.
* `leaked_sessions_across_splits`: Set intersections of `collection_session_id`.
* `leaked_locations_across_splits`: Warnings for overlapping `collection_location_id`.
* `leakage_status`: Returns `CLEAN_ISOLATED` or `CRITICAL_LEAKAGE_DETECTED`.

---

## 5. Verification Test Evidence

The leakage detection framework is verified in unit tests:
* [test_data_leakage.py](file:///d:/leaf-diseases-detector-main/research/field_benchmark/tests/test_data_leakage.py) verified:
  - Clean split passes with `CLEAN_ISOLATED`.
  - Injected specimen leakage between `Development` and `Blind_Test` is immediately caught.
  - Injected session leakage is flagged with `CRITICAL_LEAKAGE_DETECTED`.
* [test_duplicate_detection.py](file:///d:/leaf-diseases-detector-main/research/field_benchmark/tests/test_duplicate_detection.py) verified:
  - Multi-split duplicate IDs flagged.
  - Byte-identical SHA-256 collision flagged.
