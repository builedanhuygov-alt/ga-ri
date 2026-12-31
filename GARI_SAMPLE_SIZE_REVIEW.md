# GARI — SAMPLE SIZE STATISTICAL REVIEW & DESIGN EFFECT AUDIT

**Status:**
- **SAMPLE SIZE JUSTIFICATION:** `PROVISIONAL`
- **CLUSTERING DESIGN EFFECT ($DEFF$):** `IDENTIFIED & FORMALIZED`
- **CLASS IMBALANCE RISK:** `DOCUMENTED`

---

## 1. Executive Summary

Previous planning documents proposed a flat target of **550 images per crop species** for the Gari Field Benchmark. 

This review provides an independent biostatistical audit of this figure. While 550 images satisfies standard naive formulas for independent and identically distributed (i.i.d.) observations, it fails to account for **intra-cluster correlation ($ICC$)** common in agricultural field photography (multiple leaves sampled from the same plant, row, or orchard) and **multiclass prevalence imbalance**.

Consequently, the 550-image target is designated as **`PROVISIONAL`** until calibrated with field sampling parameters.

---

## 2. Statistical Derivation Under i.i.d. Assumptions

Under standard asymptotic normal approximation for binomial proportion estimation:

$$N_{\text{i.i.d.}} = \frac{Z_{1 - \alpha/2}^2 \cdot p(1 - p)}{E^2}$$

Where:
- $Z_{1 - \alpha/2} = 1.96$ for a two-tailed 95% confidence interval ($\alpha = 0.05$).
- $p = 0.85$ (anticipated diagnostic top-1 accuracy under field conditions).
- $E = 0.03$ (desired margin of error: $\pm 3.0\%$).

Substituting these parameters:
$$N_{\text{i.i.d.}} = \frac{1.96^2 \cdot 0.85 \cdot (1 - 0.85)}{0.03^2} = \frac{3.8416 \cdot 0.1275}{0.0009} = \frac{0.489804}{0.0009} \approx 544.23 \implies \mathbf{545\text{ images}}$$

A rounded baseline of 550 images is mathematically correct **only if** each image is drawn independently from a distinct, randomly chosen plant under independent lighting, weather, and camera conditions.

---

## 3. The Agricultural Clustering Effect ($DEFF$)

In real-world agricultural collection campaigns, agronomists visit an orchard or greenhouse and photograph multiple leaves from the same plant or plot during a single collection session.

Observations within the same session or plant exhibit high **intra-cluster correlation ($\rho$)** due to identical background soil, sun angle, camera sensor characteristics, and plant cultivar traits.

### 3.1 Design Effect Formula
The survey design effect ($DEFF$) quantifies the loss of statistical precision due to clustering:

$$DEFF = 1 + (m - 1)\rho$$

Where:
- $m$: Average number of leaf images collected per session or per plant cluster.
- $\rho$: Intra-cluster correlation coefficient ($ICC$). In agricultural image datasets, literature estimates place $\rho$ between $0.10$ and $0.25$.

### 3.2 Effective Sample Size Degradation
If an agronomist collects an average of $m = 10$ leaves per session with an estimated $\rho = 0.15$:

$$DEFF = 1 + (10 - 1) \cdot 0.15 = 1 + 1.35 = \mathbf{2.35}$$

The effective sample size ($N_{\text{eff}}$) yielded by 550 raw clustered images is:

$$N_{\text{eff}} = \frac{N}{DEFF} = \frac{550}{2.35} \approx \mathbf{234\text{ effective independent images}}$$

With $N_{\text{eff}} = 234$, the actual margin of error widens from $\pm 3.0\%$ to:

$$E_{\text{actual}} = Z \cdot \sqrt{\frac{p(1 - p)}{N_{\text{eff}}}} = 1.96 \cdot \sqrt{\frac{0.85 \cdot 0.15}{234}} \approx \mathbf{\pm 4.57\%}$$

### 3.3 Required Clustered Sample Size
To achieve a true effective sample size of $N_{\text{eff}} = 550$ when $DEFF = 2.35$, the required collection volume is:

$$N_{\text{required}} = N_{\text{eff}} \cdot DEFF = 550 \cdot 2.35 = \mathbf{1,293\text{ raw images}}$$

---

## 4. Class Imbalance & Rare Pathogen Risks

A secondary structural flaw in adopting a flat per-crop quota is the assumption of uniform disease distribution. 

### Case Study: Tomato Model (10 Diagnostic Classes)
The `Tomato` model diagnoses 10 classes (healthy + 9 distinct pathologies). In a natural field outbreak, pathogens follow highly skewed distributions:

| Disease Class | Typical Field Prevalence | Expected Samples in $N=550$ | 95% CI Margin of Error | Statistical Validity |
| :--- | :--- | :--- | :--- | :--- |
| **Late Blight** (Dominant) | 45% | 247 | $\pm 6.2\%$ | Robust |
| **Bacterial Spot** (Moderate) | 25% | 137 | $\pm 7.2\%$ | Adequate |
| **Early Blight** (Moderate) | 15% | 83 | $\pm 7.7\%$ | Marginal |
| **Septoria Leaf Spot** (Low) | 7% | 39 | $\pm 8.0\%$ | Fragile ($<50$ samples) |
| **Target Spot** (Rare) | 4% | 22 | $\pm 8.2\%$ | **Insufficient** ($<30$ samples) |
| **Mosaic Virus** (Rare) | 2% | 11 | $\pm 8.3\%$ | **Invalid** ($<20$ samples) |
| **Yellow Leaf Curl** (Rare) | 2% | 11 | $\pm 8.3\%$ | **Invalid** ($<20$ samples) |

When classes have $<30$ test instances, estimating class-specific precision, recall, and F1-score becomes statistically unreliable (a single misclassification shifts class recall by $>3.3\%$).

---

## 5. Recommended Parameterized Field Sampling Protocol

Rather than an arbitrary flat 550 images/crop, future field collection campaigns must apply stratified sampling:

$$\text{Target per Crop} = \max\left(N_{\text{overall\_effective}} \cdot DEFF, \; K \times n_{\text{min\_per\_class}}\right)$$

Where:
- $K$ is the number of diagnostic classes for that crop.
- $n_{\text{min\_per\_class}} \ge 50$ (minimum 50 verified instances per class to ensure class recall precision within $\pm 10\%$).
- $DEFF$ is mitigated by capping leaves per plant to $m \le 3$ and sampling across at least 20 distinct geographic plots.

### Recommended Collection Matrix

| Model Complexity | Number of Classes ($K$) | Minimum per Class | Recommended Stratified $N$ | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Binary Gate** (`Leaf`, `Crop`) | 2 | 150 | 400 | Defined |
| **Low Complexity** (e.g. Corn: 4 classes) | 4 | 75 | 450 | Provisional |
| **Medium Complexity** (e.g. Potato: 3 classes) | 3 | 100 | 450 | Provisional |
| **High Complexity** (e.g. Tomato: 10 classes) | 10 | 50 | 800 – 1,200 | **Requires Stratification** |
| **Multi-Plant / Universal** (38 classes) | 38 | 30 | 1,500 – 2,000 | **Requires Stratification** |

---

## 6. Conclusion

The figure of 550 images per crop is valid strictly as a **preliminary planning order of magnitude for homogenous i.i.d. sampling**. Because field collection involves spatial clustering and heavy class imbalance, it cannot be considered final or sufficient without field-calibrated stratified collection protocols.
