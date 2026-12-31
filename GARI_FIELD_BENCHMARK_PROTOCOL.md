# GARI — FIELD BENCHMARK & SCIENTIFIC VALIDATION PROTOCOL
**Document Reference:** `GARI-FIELD-BENCHMARK-PROTO-V1`  
**Author Authority:** Senior ML Research Engineer, Computer Vision Engineer & QA Architect  
**Scope:** In-The-Wild Agricultural Evaluation Protocol for Gari AI Vision Models  
**Evaluation Standard:** Independent, Reproducible, Field-Ground-Truthed Empirical Validation  
**Current Field Validation Status:** `FIELD VALIDATION: NOT YET ESTABLISHED`

---

## 1. Scientific Motivation & Problem Statement

### 1.1 The Laboratory vs Field Domain Gap
Agricultural computer vision models trained primarily or evaluated on public datasets such as PlantVillage suffer from severe distribution shift when deployed in commercial agriculture:
1. **Background Artifacts:** Laboratory datasets feature excised leaves pinned against uniform gray, black, or white backgrounds. Models frequently latch onto background artifacts, shadows, or scanner textures rather than botanical pathological features.
2. **Illumination Invariance:** Outdoor agricultural environments exhibit dynamic direct solar radiation, harsh specularity, backlighting, canopy shadowing, and diffused overcast conditions that alter chromaticity and gradient contours.
3. **Compound & Non-Monolithic Pathology:** Field plants frequently present multiple concurrent stress factors (e.g. nitrogen deficiency combined with early fungal infection, secondary saprophytic colonization, or insect chew damage).
4. **Resolution & Perspective Distortion:** Field imagery captured by farmers via hand-held mobile devices exhibits variable focal length, motion blur, radial lens distortion, and varied leaf angles.

### 1.2 Core Research Questions (RQ)
The Gari Field Benchmark protocol is designed to provide definitive empirical answers to the following research questions:
* **RQ1 (Species Disambiguation):** Can the model accurately differentiate target agricultural crop foliage from surrounding weeds, soil, non-target crops, and non-foliar objects under natural field conditions?
* **RQ2 (Pathological Discriminability):** Does the model maintain high diagnostic accuracy on confirmed foliar diseases under diverse in-situ field conditions?
* **RQ3 (Environmental Robustness):** How does diagnostic performance degrade across variations in lighting condition, background foliage density, camera hardware, and leaf visibility?
* **RQ4 (Selective Abstention / Rejection):** Does the system reliably detect and reject low-quality, out-of-domain, or unclassifiable inputs rather than producing high-confidence hallucinations?
* **RQ5 (Confidence Calibration):** Do output softmax probabilities correspond to true empirical posterior accuracy, or does the network exhibit pathological overconfidence on field errors?
* **RQ6 (Cross-Crop Performance Parity):** Does diagnostic reliability vary significantly across differing crop architectures and disease morphology?
* **RQ7 (Scientific Reproducibility):** Are all empirical evaluations bit-for-bit reproducible across independent runs under fixed checkpoints and deterministic evaluation configs?

---

## 2. Experimental Hypotheses

* **Hypothesis 1 (Domain Degradation):** Unaugmented models evaluated on raw in-situ field imagery will exhibit a statistically significant reduction in Macro-F1 ($\Delta \text{Macro-F1} \ge 15\%$) relative to laboratory validation splits.
* **Hypothesis 2 (Confidence Miscalibration):** Deep convolutional classifiers evaluated on out-of-distribution field imagery will display elevated Expected Calibration Error ($\text{ECE} > 0.15$), with a non-zero high-confidence error rate ($\ge 5\%$ of misclassifications occurring at confidence $\ge 0.85$).
* **Hypothesis 3 (Selective Prediction Gain):** Implementing a calibrated confidence rejection threshold ($\tau = 0.70$) will significantly decrease Selective Risk ($R(f, \tau) \le 0.08$) while maintaining operational coverage ($C(\tau) \ge 0.75$).

---

## 3. Priority Crop Target Matrix

The benchmark prioritizes 7 strategic agricultural crops:

| Priority | Crop Species | Vietnamese Name | Botanical Name | Active Model Support in Gari |
| :---: | :--- | :--- | :--- | :---: |
| **1** | **Coffee** | Cà phê | *Coffea arabica / canephora* | **Supported** (Crop-specific model active) |
| **2** | **Pepper** | Hồ tiêu | *Piper nigrum* | **Supported** (Crop-specific model active) |
| **3** | **Rice** | Lúa | *Oryza sativa* | **Supported** (Crop-specific model active) |
| **4** | **Durian** | Sầu riêng | *Durio zibethinus* | **Unsupported / Standby** (Tests out-of-domain rejection) |
| **5** | **Tomato** | Cà chua | *Solanum lycopersicum* | **Supported** (Crop-specific model active) |
| **6** | **Chili** | Ớt | *Capsicum annuum* | **Supported** (Crop-specific model active) |
| **7** | **Corn** | Ngô / Bắp | *Zea mays* | **Supported** (Crop-specific model active) |

*Note on Durian:* Durian is currently not among the 42 specialized models in `models/`. It serves as a mandatory out-of-domain negative control to verify that Gari's rejection gate and plant router abstains rather than misclassifying Durian leaves into other species.

---

## 4. Standardized Field Acquisition Protocol

To prevent collection bias, physical image acquisition must adhere to strict environmental stratification:

### 4.1 Stratified Lighting Conditions
1. **Direct Sunlight:** High noon, clear sky, strong specular reflections and cast shadows.
2. **Overcast Diffused:** Uniform diffused natural lighting under cloud cover.
3. **Canopy Shade:** Sub-canopy ambient diffuse light with low direct illumination.
4. **Golden Hour:** Low sun angle ($< 30^\circ$), warm chromatic shift, long directional shadows.
5. **Artificial / Indoor:** Extension office or packhouse fluorescent/LED lighting.
6. **Backlit:** Strong illumination source located behind the leaf target.

### 4.2 Background Complexity Strata
1. **In-Situ Foliage:** Natural unmanipulated leaf surrounded by dense canopy foliage.
2. **Complex Soil / Weeds:** Background containing soil, ground litter, weeds, and irrigation pipes.
3. **Hand-Held:** Leaf held by farmer or collector hand in the field.
4. **Uniform Backdrop:** Neutral white or gray inspection card placed behind leaf for baseline comparison.

### 4.3 Hardware Diversity
Imagery must be collected across at least three mobile camera tiers:
* Tier 1: Premium smartphone camera ($\ge 48\text{ MP}$, computational HDR).
* Tier 2: Mid-range smartphone camera ($12\text{--}48\text{ MP}$, standard processing).
* Tier 3: Budget smartphone / agricultural IoT sensor ($5\text{--}12\text{ MP}$, fixed focus or higher sensor noise).

---

## 5. Execution & Computational Constraints

1. **Hardware & Process Budget:** All evaluations run on local CPU worker, adhering to the Single-Active-Model Architecture ($\le 3,000\text{ MB}$ RSS limit).
2. **Deterministic Preprocessing:** Fixed input dimensions $(224 \times 224)$, bicubic interpolation, ImageNet mean/std normalization.
3. **Zero Weight Alteration:** Checkpoint weights must bit-for-bit match [GARI_CHECKPOINT_HASH_MANIFEST.csv](file:///d:/leaf-diseases-detector-main/GARI_CHECKPOINT_HASH_MANIFEST.csv). No fine-tuning, pruning, or quantization may occur during benchmark execution.
4. **Separation of Raw Data from Reporting:** Raw float32 logits and probabilities must be logged directly before calculating summary statistics.

---

## 6. Official Field Benchmark Declaration

```
================================================================================
                    GARI FIELD BENCHMARK STATUS DECLARATION
================================================================================
CURRENT STATE:           NO FIELD DATA — BENCHMARK NOT YET VALIDATED
VALIDATED SAMPLES:       0 (Zero verified Level A agricultural field images)
PUBLISHED ACCURACY:      NOT YET ESTABLISHED
ALLOWED CLAIMS:          Codebase verification & infrastructure readiness only
PROHIBITED CLAIMS:       Commercial field accuracy, field robustness, field parity
================================================================================
```
This protocol mandates that until physical field imagery is collected and verified by accredited plant pathologists, no field accuracy percentage may be published or claimed.
