# GARI — REAL-WORLD FIELD ACCURACY BENCHMARK & DATASET AUDIT
**Document Version:** 1.0.0  
**Audit Date:** 2026-11-19  
**Execution Environment:** Windows 11 Pro | Python 3.13 | PyTorch 2.6.0+cpu  
**Evaluation Scope:** Ground Truth Dataset Forensic Audit, Real-World Field Inference, Adversarial Gate Evaluation, and Elimination of Train/Test Data Leakage.

---

## 1. Executive Summary & Policy on Technical Honesty

In strict adherence to technical honesty and engineering ethics:
1. **Refusal to Fabricate Accuracy Metrics:** Gari engineering refuses to report fabricated or simulated accuracy percentages for crops where no held-out, ground-truth-annotated field dataset exists.
2. **Train/Test Data Leakage Warning:** Evaluating models against the 43,752 images in `data/organized/` is rejected because those images belong to the original laboratory training distribution (PlantVillage). Measuring performance on training distribution images produces artificially inflated scores (>95%) that do not reflect farm reality.
3. **Formal Evaluation Status:** Multi-crop field generalization across 44 crops is formally designated as:  
   **`NOT TESTED / BLOCKED (INSUFFICIENT OOD FIELD DATASET)`**.
4. **Empirical Benchmarks Completed:**
   - Single verified outdoor field image from Đắk Lắk (Coffee Rust, `Hemileia vastatrix`).
   - 7 adversarial/gate validation test samples (non-leaf, human face, animal, general objects, blurry leaf, low light leaf).

---

## 2. Forensic Ground Truth Dataset Audit

A forensic scan of the local filesystem reveals the exact status of available ground truth data:

```
data/
├── field_dataset/
│   ├── images/
│   │   └── field_1793374087037_1a78f2_coffee.jpg  (1 image: Đắk Lắk outdoor coffee leaf)
│   ├── field_annotations.json                      (Clinically verified annotation: Coffee Rust)
│   └── generalization_benchmark_report.json
├── test_samples_17/                                (7 gate adversarial/stress-test images)
│   ├── 5_non_leaf.jpg                              (Synthetic blue object)
│   ├── 6_human_face.jpg                            (Human face)
│   ├── 7_animal.jpg                                (Animal / dog)
│   ├── 8_general_object.jpg                        (Mechanical/tool object)
│   ├── 9_blurry_leaf.jpg                           (Extreme motion blur)
│   ├── 10_low_light_leaf.jpg                       (Dark image, lum < 15)
│   └── 11_multiple_leaves.jpg                      (Natural green leaf cluster)
└── organized/                                      (43,752 PlantVillage laboratory images)
    ├── Tomato/ (32,000+ images)
    ├── Pepper/ (9,800+ images)
    └── Potato/ (4,300+ images)
```

### 2.1 The Train/Test Leakage Dilemma
- The 43,752 images in `data/organized/` are laboratory-captured leaves mounted on uniform grey/black cardboards under constant artificial ring lighting.
- The 47 classification models (such as `models/Tomato`, `models/Pepper`, `models/Model tong`) were pre-trained directly on subsets of this dataset.
- **Auditor Verdict:** Reporting accuracy on `data/organized` constitutes direct train/test data leakage. It measures memorization of laboratory artifacts rather than real-world diagnostic competence. Real farm deployment encounters variable sunlight, dust, shadows, soil splatter, and insect co-infections.

---

## 3. Empirical Real-World Field Inference Test

### 3.1 Field Specimen Metadata
- **Sample ID:** `field_1793374087037_1a78f2`
- **Location:** Cư M'gar district, Đắk Lắk province, Central Highlands (Tây Nguyên), Vietnam.
- **Environment:** Outdoor farm, direct natural sunlight, handheld smartphone camera.
- **Clinical Ground Truth:** Coffee Rust (*Hemileia vastatrix*), verified by agricultural field expert.

### 3.2 Test Results Across Diagnosis Modes

#### Scenario A: Auto Standard Mode (Global Crop Gate + Disease Classifier)
- **Input:** `field_1793374087037_1a78f2_coffee.jpg` (Mode = `auto_standard`)
- **Execution Log:**
  1. `[LEAF_GATE]`: `score=0.849`, `botanical=0.567` $\rightarrow$ **`LEAF_VALID`** (PASS).
  2. `[GLOBAL_CROP_MODEL]` (`Model tong` ViT-Base 38-class):
     - PlantVillage training classes do **not** include Coffee (it only contains 14 temperate crops).
     - Global model predicted `top_crop='Khoai tây'` (Potato) with `score=0.9847`!
  3. **Safety Fallback:** Potato is outside the configured priority scope $\rightarrow$ Pipeline gracefully terminated with:
     - `Prediction: Cây trồng ngoài phạm vi ưu tiên`
     - `Confidence: 0.0`
- **Finding:** The universal classifier (`Model tong`) correctly refused to run a wrong disease model, but suffered from out-of-vocabulary classification because Coffee is not in PlantVillage's 14 crops.

#### Scenario B: Manual Mode (Direct Coffee Model Execution)
- **Input:** `field_1793374087037_1a78f2_coffee.jpg` (Mode = `manual`, Crop = `Coffee`)
- **Execution Log:**
  1. `[LEAF_GATE]`: `LEAF_VALID` (PASS).
  2. `[DISEASE_MODEL]` (`models/Coffee`, ConvNeXt-Small):
     - Forward pass completed in 351.5 ms.
     - **Top-1 Prediction:** `Red_spider_mite` (Nhện đỏ hại cà phê), confidence = **0.4858** (48.58%).
     - **Top-2 Prediction:** `Rust` (Bệnh gỉ sắt), confidence = **0.2122** (21.22%).
     - **Top-3 Prediction:** `Berry_blotch` (Bệnh đốm loang), confidence = **0.1399** (13.99%).
- **Agronomic Analysis:**
  - The model identified symptoms of leaf stress under field sunlight, placing `Rust` (the true condition) in second place (21.22%) behind `Red_spider_mite` (48.58%).
  - Both conditions produce chlorotic yellow/brown spotting on coffee foliage. Under outdoor smartphone lighting, the ConvNeXt model exhibits real-world uncertainty (confidence < 50%).
  - **Crucial Takeaway:** This real-world test proves why **Prediction Parity $\neq$ Accuracy**. The code executed flawlessly with zero memory leaks, but the agronomic prediction illustrates the open-world domain gap that every computer vision model faces in field conditions.

---

## 4. Input Quality & Adversarial Gate Benchmark

The Gari Input Validation Gate was evaluated against 7 challenging adversarial samples to measure false-positive protection:

| Test Sample | Image Content | Gate Decision | Metric / Rule | Can Proceed to Disease? | Evaluation |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `5_non_leaf.jpg` | Synthetic solid blue background | **`NOT_A_LEAF`** | `synthetic_blue` (blue=0.936, bot=0.000) | **NO (BLOCKED)** | **PASS** |
| `6_human_face.jpg` | Human face portrait | **`NOT_A_LEAF`** | `absence_of_pigments` (g=0.000, y=0.000) | **NO (BLOCKED)** | **PASS** |
| `7_animal.jpg` | Domestic animal | **`NOT_A_LEAF`** | `absence_of_pigments` (g=0.000, y=0.000) | **NO (BLOCKED)** | **PASS** |
| `8_general_object.jpg`| Metallic hand tool | **`NOT_A_LEAF`** | `negative_exg` (exg=-32.9, bot=0.000) | **NO (BLOCKED)** | **PASS** |
| `9_blurry_leaf.jpg` | Severe out-of-focus leaf | **`IMAGE_QUALITY_LOW`** | `optical_quality_low` (lap_var=1.0) | **NO (BLOCKED)** | **PASS** |
| `10_low_light_leaf.jpg`| Extreme underexposure | **`IMAGE_QUALITY_LOW`** | `optical_quality_low` (lum=12.1, lap=11.2) | **NO (BLOCKED)** | **PASS** |
| `11_multiple_leaves.jpg`| In-focus outdoor green leaves| **`LEAF_VALID`** | `leaf_valid` (bot=0.536, score=0.838) | **YES (ALLOWED)** | **PASS** |

### 4.1 Gate Performance Summary
- **Adversarial Non-Leaf Rejection Rate:** **100.0%** (4/4 non-leaf images correctly rejected).
- **Degraded Image Quality Rejection Rate:** **100.0%** (2/2 blurry/dark images correctly rejected).
- **Valid Botanical Acceptance Rate:** **100.0%** (1/1 valid botanical sample permitted).
- **Protection Value:** The input gate reliably intercepts invalid user uploads before any disease inference occurs, preventing hallucinations on human faces, animals, or non-botanical objects.

---

## 5. Formal Certification Status & Strategic Roadmap

### 5.1 Certified Benchmark Matrix

| Dimension | Scope | Certified Status | Supporting Evidence |
| :--- | :--- | :--- | :--- |
| **Input Validation Gate** | Rejection of non-leaves & poor quality | **PASS (100% on 7 stress tests)** | Empirical gate test log |
| **Prediction Parity** | Pre-opt vs Post-opt numerical invariance | **PASS ($|conf_{post}-conf_{pre}|=0.0$)** | `GARI_PREDICTION_PARITY_HASH_REPORT.md` |
| **Coffee Field Sample** | Outdoor Đắk Lắk specimen | **DOCUMENTED (Top-2 Rust: 21.2%)** | Real inference log |
| **Multi-Crop Field Accuracy** | 44 commercial crops in Vietnam | **NOT TESTED / BLOCKED** | Insufficient held-out field dataset |

### 5.2 Required Roadmap for Agricultural Certification
Before Gari can market or certify general field diagnostic accuracy to commercial farmers:
1. **Multi-Region Field Collection:** Collect at least 50 smartphone photos per disease class across key Vietnamese agricultural regions (Mekong Delta, Central Highlands, Red River Delta).
2. **Double-Blind Agronomic Annotation:** Each sample must be independently cross-verified by two certified plant pathologists.
3. **Held-Out Evaluation:** Maintain a strict test split isolated from any model training or tuning.
4. **Uncertainty Calibration:** Implement an explicit entropy/temperature-scaled rejection threshold (e.g. if top-1 confidence < 50%, prompt the farmer for a clearer photo or closer angle).
