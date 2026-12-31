# GARI — SCIENTIFIC VALIDATION PLAN & STATISTICAL PROTOCOL
**Document Reference:** `GARI-SCI-VALIDATION-PLAN-V1`  
**Standard Compliance:** Publication-grade empirical methodology for agricultural computer vision  
**Audit Scope:** Statistical hypothesis testing, sample size calculation, field sampling, and threats to validity

---

## 1. Research Aims & Hypotheses Formalization

### Specific Aims
* **Aim 1:** Measure the generalization gap between in-laboratory benchmark performance (PlantVillage baseline) and in-the-wild agricultural field performance across 7 priority crops.
* **Aim 2:** Evaluate the empirical calibration and reliability of deep convolutional networks under unconstrained outdoor illumination and background clutter.
* **Aim 3:** Quantify the reduction in false-positive diagnostic interventions achievable through confidence-based selective prediction and botanical gating.

---

## 2. Statistical Methodology & Sample Size Power Analysis

### 2.1 Sample Size Calculation for Statistical Power
To estimate an expected field top-1 accuracy $p \approx 0.85$ with a margin of error $E = 0.03$ at a $95\%$ confidence level ($\alpha = 0.05, Z_{1-\alpha/2} = 1.96$):
$$N = \frac{Z^2 \cdot p(1 - p)}{E^2} = \frac{(1.96)^2 \cdot 0.85 \cdot 0.15}{(0.03)^2} = \frac{3.8416 \cdot 0.1275}{0.0009} \approx 544 \text{ samples per crop}$$
* **Benchmark Target:** Minimum **550 verified Level A field images per crop species**.
* **Overall Target across 7 Priority Crops:** $\ge 3,850$ total field images ($\approx 2,500$ in Blind Test and Validation splits).

### 2.2 Confidence Intervals
* **Binomial Accuracy (Wilson Score Interval):**
  $$\hat{p} \pm \frac{Z \sqrt{\frac{\hat{p}(1-\hat{p})}{N} + \frac{Z^2}{4N^2}}}{1 + \frac{Z^2}{N}}$$
* **Macro-F1 & ECE (Non-Parametric Bootstrap):**
  Empirical $95\%$ confidence intervals derived via $B = 1,000$ bootstrap resamples of the evaluation split, computing the 2.5th and 97.5th percentiles of the bootstrap distribution.

### 2.3 Hypothesis Testing
* **McNemar's Paired Test:** Used to evaluate whether differences in classification accuracy between the Baseline model and an Alternative model on the identical field test set are statistically significant ($p < 0.05$):
  $$\chi^2 = \frac{(|b - c| - 1)^2}{b + c}, \quad \text{where } b = \text{Model 1 correct / Model 2 incorrect}, c = \text{vice versa}$$

---

## 3. Physical Field Collection & Geographic Stratification

Data collection will be partitioned across Vietnam's primary agro-ecological production regions:

| Priority Crop | Target Agro-Ecological Region | Target Provinces | Key Pathologies to Sample |
| :--- | :--- | :--- | :--- |
| **Coffee** | Central Highlands (Tây Nguyên) | Đắk Lắk, Lâm Đồng, Gia Lai | Leaf Rust (*Hemileia vastatrix*), Cercospora, Anthracnose |
| **Pepper** | Central Highlands & Southeast | Gia Lai, Đắk Nông, Bình Phước | Quick Wilt (*Phytophthora*), Yellow Wilt, Anthracnose |
| **Rice** | Mekong River Delta & Red River Delta | An Giang, Đồng Tháp, Thái Bình | Rice Blast (*Magnaporthe*), Bacterial Blight, Brown Spot |
| **Tomato** | South Central Highlands | Lâm Đồng (Đơn Dương, Đức Trọng) | Early Blight, Late Blight, Bacterial Spot, Mosaic Virus |
| **Chili** | South Central & Mekong Delta | Quảng Nam, Tiền Giang, Đồng Tháp | Anthracnose (*Colletotrichum*), Leaf Curl Virus, Wilt |
| **Corn** | Northern Midlands & Central Highlands | Sơn La, Đắk Lắk | Northern Leaf Blight, Common Rust, Gray Leaf Spot |
| **Durian** | Mekong Delta & Central Highlands | Tiền Giang, Bến Tre, Đắk Lắk | Phytophthora Foot/Leaf Rot, Algal Leaf Spot (Out-of-domain) |

---

## 4. Threats to Scientific Validity

### 4.1 Internal Validity
* **Annotator Confirmation Bias:** Annotators may subconsciously confirm an AI prediction if visible.  
  *Mitigation:* Double-blind labeling; annotators never see model predictions during ground-truth assignment.
* **Co-Infection Confounding:** Leaves harboring multiple simultaneous diseases may yield ambiguous single-label classification.  
  *Mitigation:* Explicit `disease_status: "Multiple_Conditions"` schema classification; co-infections are evaluated in a dedicated multi-label robustness slice.

### 4.2 External Validity
* **Seasonal / Phenological Shift:** Pathogen expression changes between dry and rainy seasons.  
  *Mitigation:* Longitudinal collection spanning both wet and dry cycles across each target province.
* **Cultivar Variation:** Distinct genetic cultivars (e.g. Robusta vs Arabica coffee) have differing leaf morphologies.  
  *Mitigation:* Recording specific cultivar in metadata and stratifying evaluation across cultivars.

### 4.3 Construct Validity
* **Proxy Metric Limitations:** Top-1 accuracy does not capture the economic severity of a diagnostic error. A false negative on an epidemic pathogen is far more damaging than a false positive on a cosmetic spot.  
  *Mitigation:* Reporting cost-sensitive Selective Risk and disease-specific sensitivity alongside raw accuracy.
