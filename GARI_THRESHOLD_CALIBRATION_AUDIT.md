# GARI — THRESHOLD CALIBRATION AUDIT REPORT

**Workspace:** `D:\leaf-diseases-detector-main`  
**Branch:** `feature/crop-scope-gate`  
**Audit Date:** 2026-11-22  
**Audit Protocol:** Rigorous Mathematical Formulation & Calibration Audit  
**Budget Consumed:** Exactly 0 VND  

---

## 1. Scope & Objective

This report audits the exact numerical thresholds employed across the Gari diagnosis pipeline, covering `gari_inference_engine.py` and `gari_crop_registry.py`. Each threshold was evaluated for:
- Exact source code location.
- Mathematical formulation.
- Empirical calibration evidence (or absence thereof).
- False Acceptance Rate (FAR) risk (allowing alien/OOD samples into the specialist).
- False Rejection Rate (FRR) risk (blocking genuine diseased or atypical target leaves).

---

## 2. Threshold Audit Matrix

| Threshold | Exact Code Location | Mathematical Definition | Calibration Status | False Acceptance Risk (FAR) | False Rejection Risk (FRR) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Target Crop Probability Floor (15%)** | `gari_inference_engine.py:1722` | $(\text{top1} \notin \text{Target}) \land \left(\sum_{c \in \text{Target}} P(c) < 0.15\right)$ | **Unbounded Heuristic** (No ROC/PR curves or empirical validation set) | Alien leaves that trigger weak accidental activations ($\ge 15\%$) slip past the filter. | Heavily necrotic, chlorotic, or atypical target leaves with diffuse probability across 38 classes are falsely rejected. |
| **2. Tomato Alien Threshold for Black Pepper (50%)** | `gari_inference_engine.py:1775` | $\sum_{c \in \text{Tomato}} P(c) \ge 0.50$ | **Heuristic Patch** (Engineered solely to stop Tomato-Pepper leakage) | All other alien crops (Coffee, Potato $< 50\%$, Maize, weeds) pass unchecked into Black Pepper specialist. | Genuine pepper leaves with extreme spot blights that resemble tomato blights on ViT could be falsely rejected if $P(\text{Tomato}) \ge 0.50$. |
| **3. Specialist Confidence Floor (40%)** | `gari_inference_engine.py:1825` | $\max_{c} \text{Softmax}(z_c) < 0.40$ | **Unbounded Heuristic** (Arbitrary probability cutoff) | **Critical Risk:** Closed-set ConvNeXt models routinely produce 60%–90% confidence on completely alien crops (e.g. Coffee $\rightarrow$ Tomato: 69.52%). | Mild, early-stage genuine infections with low contrast lesions and softmax scores between 30%–39% are rejected. |
| **4. Specialist Margin Floor (0.10)** | `gari_inference_engine.py:1824-1825` | $(\text{top1} - \text{top2} < 0.10) \land (\text{top1} < 0.50)$ | **Unbounded Heuristic** | Does not protect against overconfident single-class hallucinations on alien images. | Co-infections, mixed symptom presentations, or borderline stages with two competing diagnoses are blocked. |
| **5. Optical Quality Laplacian Variance (15000.0)** | `gari_inference_engine.py:301` | $\text{Var}(\Delta I) > 15000.0$ | **Empirical Heuristic Cutoff** | Low-frequency noise or moderate Gaussian blur slips through. | High-contrast macro shots, needle-like foliage, sharp serrated leaf margins, or fine vein reticulation exceed 15000 and get rejected. |
| **6. Rice Blade Aspect Ratio (1.25)** | `gari_crop_registry.py:473` | $\frac{\max(W, H)}{\min(W, H)} < 1.25 \land W,H \ge 256$ | **Geometrically Flawed** (Evaluates image file size, NOT leaf contour) | Broad leaves photographed in portrait/landscape format ($> 1.25$) bypass this check completely. | **100% Rejection:** Genuine elongated rice leaves photographed in square (1:1) mode have ratio 1.00 and are always rejected! |

---

## 3. Deep-Dive Mathematical Formulations & Trade-Offs

### 3.1. Target Crop Probability Floor (15%)
```python
# gari_inference_engine.py:1722
if (top1_idx not in target_indices) and (target_prob < 0.15):
    return {"status": "crop_mismatch_suspected", ...}
```
- **Mathematical Form:**
  $$P(\text{target}) = \sum_{j \in \mathcal{C}_{\text{target}}} \frac{e^{z_j}}{\sum_{k=1}^{38} e^{z_k}} < 0.15$$
- **Critique:** The threshold $0.15$ is mathematically loose. In a 38-class distribution, a uniform distribution allocates $1/38 \approx 0.0263$ (2.63%) per class. For tomato (which has 10 classes in PlantVillage), uniform random guessing sums to $10 \times 0.0263 = 26.3\%$, which exceeds the $15\%$ threshold! Thus, pure uniform noise would actually pass this check!

### 3.2. Tomato Alien Threshold for Black Pepper (50%)
```python
# gari_inference_engine.py:1775
if tomato_prob >= 0.50:
    return {"status": "crop_mismatch_suspected", ...}
```
- **Mathematical Form:**
  $$P(\text{Tomato}) = \sum_{j \in \mathcal{C}_{\text{Tomato}}} P(c_j) \ge 0.50$$
- **Critique:** While this catches cross-crop Tomato leaves (empirical test IMG-08: tomato probability reached 98.65%), it provides zero protection against any other alien species (e.g. coffee, potato, weeds, sweet potato) unless they happen to activate the tomato classes above 50%.

### 3.3. Specialist Confidence & Margin Floors (40% and 0.10)
```python
# gari_inference_engine.py:1824-1825
margin = (top_preds[0]["confidence"] - top_preds[1]["confidence"]) if len(top_preds) > 1 else 1.0
is_uncertain = (conf_val < 0.40) or (conf_val < 0.50 and margin < 0.10)
```
- **Mathematical Form:**
  $$\text{Uncertain} \iff (\max p_i < 0.40) \lor (\max p_i < 0.50 \land p_{(1)} - p_{(2)} < 0.10)$$
- **Critique:** Closed-set deep networks exhibit severe overconfidence on Out-Of-Distribution (OOD) inputs due to the softmax normalization function:
  $$p_i = \frac{e^{z_i / T}}{\sum_j e^{z_j / T}}$$
  Because the network has never seen the alien crop during training, background textures or general green foliage activate arbitrary deep convolutional filters, generating unbounded logit activations. In empirical tests (`GARI_SPECIALIST_OOD_AUDIT.md`), Coffee leaves fed into Tomato ConvNeXt yielded $69.52\%$ confidence, completely bypassing the 40% and 50% thresholds.

### 3.4. Optical Quality Laplacian Variance (15000.0)
```python
# gari_inference_engine.py:301
if mean_lum < 16.0 or mean_lum > 250.0 or lap_var < 8.0 or lap_var > 15000.0 or color_std < 5.0:
    return {"status": "IMAGE_QUALITY_LOW", ...}
```
- **Mathematical Form:**
  $$\Delta I(x, y) = I(x+1, y) + I(x-1, y) + I(x, y+1) + I(x, y-1) - 4 I(x, y)$$
  $$\text{Var}(\Delta I) = \frac{1}{N} \sum_{x, y} (\Delta I(x, y) - \mu_{\Delta})^2 > 15000.0$$
- **Empirical Test:** A synthetic high-contrast checkerboard yielded $\text{Var}(\Delta I) = 1,040,400.0$, correctly triggering the cutoff. However, high variance in the discrete Laplacian indicates high second-order spatial gradients. This is characteristic not only of high-frequency digital noise, but also of genuine high-resolution macro photography with intricate vein reticulation or needle-like foliage. Calling this threshold a "sensor noise detector" is technically inaccurate.

### 3.5. Rice Blade Aspect Ratio (1.25)
```python
# gari_crop_registry.py:473
w, h = img.size
aspect_ratio = max(w, h) / max(min(w, h), 1)
if aspect_ratio < 1.25 and w >= 256 and h >= 256:
    return {"is_match": False, "verification_status": "MISMATCH_SUSPECTED", ...}
```
- **Mathematical Form:**
  $$\text{Aspect Ratio} = \frac{\max(W_{\text{image}}, H_{\text{image}})}{\min(W_{\text{image}}, H_{\text{image}})} < 1.25$$
- **Flaw Analysis:**
  This threshold does not measure the aspect ratio of the plant leaf; it measures the aspect ratio of the **JPEG/PNG image canvas**.
  - If a user crops a genuine long rice leaf into a square frame ($512 \times 512$), the ratio is $\frac{512}{512} = 1.00 < 1.25$, and the system rejects it as `MISMATCH_SUSPECTED`.
  - Conversely, if a user submits a broad round tomato leaf in a portrait orientation frame ($256 \times 640$), the ratio is $\frac{640}{256} = 2.50 \ge 1.25$, so it passes the rice filter!

---

## 4. Calibration Recommendations

Prior to general production deployment:
1. **Calibrate on ROC/PR Curves:** Compute optimal thresholds for $P(\text{target})$ and specialist confidence using an independent multi-crop validation dataset containing at least 500 verified field images per crop.
2. **Implement Temperature Scaling or Energy-Based OOD:** Replace raw softmax confidence with Energy-based OOD scores ($E(x) = -T \cdot \log \sum_i e^{z_i / T}$), which are significantly more robust at separating in-distribution from out-of-distribution inputs.
3. **Replace Image Aspect Ratio with Mask Contour Ratio:** Segment the leaf using Otsu thresholding or a lightweight UNet, extract the minimum area bounding rectangle (`cv2.minAreaRect`), and compute the true botanical aspect ratio from the leaf contour.
