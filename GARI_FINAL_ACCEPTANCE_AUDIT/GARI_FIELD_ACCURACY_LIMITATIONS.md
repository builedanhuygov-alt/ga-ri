# GARI — FIELD ACCURACY & MODEL CLAIMS LIMITATIONS
**Audit Date:** 2026-11-20  
**Audit Scope:** Analysis of classification claims, benchmark datasets, softmax confidence vs statistical accuracy, and real-world held-out evaluation roadmap.

---

## 1. Executive Summary

Previous project documentation frequently cited high accuracy figures (e.g. "95.32% Production Accuracy"). A rigorous audit reveals that these metrics represent **single-sample softmax prediction confidences**, not statistical dataset accuracy.

| Dimension | Documented Claim | Verified Audit Reality | Status |
| :--- | :--- | :--- | :--- |
| **Tomato Bacterial Spot** | "95.32% Accuracy" | Softmax confidence $0.953206$ on single sample (`test_leaf.jpg`) | **PASS (SINGLE SAMPLE CONFIDENCE)** |
| **Multi-Crop Accuracy** | Multi-crop verified | Tested on single synthetic green patch or unverified leaves | **CONDITIONAL PASS (FIELD DATA DEFICIT)** |
| **Ground-Truth Field Dataset** | Field benchmark | No held-out expert-labeled multi-crop test set exists | **HOLD (DATASET REQUIRED)** |

---

## 2. Statistical Confusion: Confidence vs Accuracy

A critical distinction must be enforced:
- **Softmax Confidence Score:**
  $$\text{Softmax}(z)_i = \frac{e^{z_i}}{\sum_j e^{z_j}}$$
  This is the model's posterior probability distribution over its predefined classes given a single image input.
- **Classification Dataset Accuracy:**
  $$\text{Accuracy} = \frac{\text{True Positives} + \text{True Negatives}}{\text{Total Verified Test Samples}}$$
  This requires evaluating hundreds or thousands of independently photographed, expert-validated field leaves with known ground-truth labels.

### Findings:
1. **Single Image Bias:** The reported 95.32% for Tomato is the confidence on a single test image [test_leaf.jpg](file:///d:/leaf-diseases-detector-main/test_leaf.jpg). While the model correctly identified `Bacterial Spot`, this single observation does not constitute an accuracy benchmark.
2. **Other Crops on `test_leaf.jpg`:** When that same leaf (a tomato leaf with bacterial spots) was fed into other crop models, they output:
   - Coffee: `Healthy` ($71.37\%$ confidence)
   - Black Pepper: `Healthy` ($76.22\%$ confidence)
   - Rice: `Brown Spot` ($27.17\%$ confidence)
   - Maize: `Holcus Leaf Spot` ($49.11\%$ confidence)
   These outputs show how models perform when forced to classify out-of-domain imagery, highlighting the necessity of crop classification routing and optical quality gates.

---

## 3. Ground-Truth Field Dataset Roadmap (P0 / P1 Recommendation)

To achieve commercial-grade readiness and valid statistical benchmark certification, the following field evaluation protocol is recommended:

```mermaid
flowchart TD
    A["Collection of Real Field Leaves (5 Crops x 100 Samples)"] --> B["Dual Independent Expert Agronomist Annotation"]
    B --> C["Laboratory PCR / Pathogen Confirmation (Gold Standard)"]
    C --> D["Held-Out Test Dataset Manifest (Fixed SHA-256)"]
    D --> E["Automated Benchmark Evaluation Suite"]
    E --> F["Per-Class Precision, Recall, F1-Score & Confusion Matrix"]
```

### Dataset Specifications Needed:
1. **Sample Volume:** Minimum 100 field images per crop class across varying lighting, growth stages, and leaf angles.
2. **Gold-Standard Ground Truth:** Signed labels by qualified agronomists or plant pathologists.
3. **Held-Out Isolation:** The benchmark set must never be included in training or validation splits.

---

## 4. Audit Conclusion

**FIELD ACCURACY CLAIMS:** **CONDITIONAL PASS**  
- Individual inference algorithms and single-sample confidence outputs are verified.
- Broad multi-crop statistical accuracy claims are **NOT CERTIFIED** until a formal held-out ground-truth field dataset is compiled.
