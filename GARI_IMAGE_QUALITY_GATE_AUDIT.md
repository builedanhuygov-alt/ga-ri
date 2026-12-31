# GARI — IMAGE QUALITY & MORPHOLOGY GATE AUDIT REPORT

**Workspace:** `D:\leaf-diseases-detector-main`  
**Branch:** `feature/crop-scope-gate`  
**Audit Date:** 2026-11-22  
**Audit Protocol:** Controlled Botanical Geometry & Optical Metric Verification  
**Budget Consumed:** Exactly 0 VND  

---

## 1. Executive Summary

This audit evaluated the morphological and optical quality assessment pipelines implemented in:
- `gari_crop_registry.py` (`HeuristicCropVerifier.verify_crop_match`)
- `gari_inference_engine.py` (`validate_leaf_gate`)

The audit revealed a **major architectural vulnerability** in morphological leaf verification and characterized the exact optical filtering behavior under various photographic conditions.

---

## 2. Task 3.1: Botanical Morphology & Aspect Ratio Audit

### 2.1. Architectural Flaw: Canvas Dimensions vs. Leaf Geometry
In `gari_crop_registry.py` (lines 467–469):
```python
w, h = img.size
aspect_ratio = max(w, h) / max(min(w, h), 1)
```
The algorithm measures the dimensions of the **outer image container** (`PIL.Image.size`), rather than extracting the leaf contour, minimum-area rotated bounding box, or semantic segmentation mask.

### 2.2. Empirical Morphology Verification Experiments

| Experiment Case | Image Dimensions $(W \times H)$ | True Botanical Geometry in Content | Computed Aspect Ratio | Gate Decision | Ground Truth Status | Flaw Type |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Case A: Elongated Rice Blade in Square Canvas** | $512 \times 512$ | Long, narrow vertical rice blade (true aspect ratio $> 10:1$) | **1.00** | `MISMATCH_SUSPECTED` | `BOTANICAL_SHAPE_MISMATCH` | **False Rejection (FRR):** A genuine rice blade photographed in square mode is rejected. |
| **Case B: Circular Broad Leaf in Tall Canvas** | $256 \times 640$ | Perfectly circular broad leaf (true aspect ratio $1.00:1$) | **2.50** | `CROP_MISMATCH_UNVERIFIED` (Passed rice filter) | `UNVERIFIED` | **False Acceptance (FAR):** A circular leaf inside a rectangular crop bypasses the rice aspect filter ($2.50 \ge 1.25$). |
| **Case C: Test Leaf at $0^\circ$ Orientation** | $256 \times 256$ | Standard square test leaf fixture | **1.00** | `MISMATCH_SUSPECTED` | `BOTANICAL_SHAPE_MISMATCH` | **Canvas Artifact:** Ratio 1.00 triggers rejection when crop is rice. |
| **Case D: Test Leaf Rotated $45^\circ$** | $364 \times 364$ | Test leaf fixture rotated $45^\circ$ with bounding expansion | **1.00** | `MISMATCH_SUSPECTED` | `BOTANICAL_SHAPE_MISMATCH` | **Canvas Artifact:** Rotation expands canvas equally on both axes ($364 \times 364$), keeping ratio 1.00. |
| **Case E: Test Leaf Rotated $90^\circ$** | $256 \times 256$ | Test leaf fixture rotated $90^\circ$ | **1.00** | `MISMATCH_SUSPECTED` | `BOTANICAL_SHAPE_MISMATCH` | **Canvas Artifact:** Square canvas remains square regardless of rotation. |

### 2.3. Impact of Image Resolution and Perspective
- Because the formula relies purely on $\frac{\max(W, H)}{\min(W, H)}$, scaling an image (e.g. $224 \times 224 \rightarrow 512 \times 512 \rightarrow 1024 \times 1024$) leaves the aspect ratio identical ($1.00$).
- If a farmer photographs a rice leaf from an oblique angle or diagonal perspective, or crops the photo using square camera mode (common in mobile camera apps), the image is rejected as `MISMATCH_SUSPECTED` with confidence $0.85$, preventing legitimate diagnosis.

---

## 3. Task 3.2: Optical Quality & Laplacian Variance Audit

### 3.1. Optical Filtering Rules in `validate_leaf_gate`
The optical quality gate (`gari_inference_engine.py:301`) checks 5 parameters:
1. `mean_lum < 16.0`: Severe underexposure / total darkness.
2. `mean_lum > 250.0`: Severe blowout / extreme overexposure.
3. `lap_var < 8.0`: Severe optical blur or out-of-focus capture.
4. `lap_var > 15000.0`: Extreme spatial high-frequency variation.
5. `color_std < 5.0`: Monochrome / flat color canvas.

### 3.2. Empirical Validation on Image Fixtures

| Fixture Description | Path | Dimensions | Mean Lum | Lap Var | Color Std | Leaf Gate Status | Decision Rule | Correctness |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Sharp Tomato Leaf** | `test_fixtures_colab/tomato_early_blight.jpg` | $256 \times 256$ | 103.86 | **5,304.76** | 57.49 | `LEAF_VALID` | `leaf_valid (bot=0.635, score=0.872)` | **PASS** |
| **Severe Blurry Leaf** | `test_fixtures_colab/9_blurry_leaf.jpg` | $256 \times 256$ | 104.61 | **1.00** | 16.59 | `IMAGE_QUALITY_LOW` | `optical_quality_low (lap=1.0)` | **PASS** |
| **Low-Light / Dark Leaf** | `test_fixtures_colab/10_low_light_leaf.jpg` | $256 \times 256$ | **12.15** | 11.18 | **2.49** | `IMAGE_QUALITY_LOW` | `optical_quality_low (lum=12.1)` | **PASS** |
| **Cluttered / Multiple Leaves** | `data/test_samples_17/11_multiple_leaves.jpg` | $512 \times 256$ | 104.22 | **4,377.38** | 43.85 | `LEAF_VALID` | `leaf_valid (bot=0.536, score=0.838)` | **PASS** (High botanical ratio) |
| **Synthetic Non-Leaf** | `test_fixtures_colab/5_non_leaf.jpg` | $256 \times 256$ | 100.41 | 1,539.05 | 57.66 | `NOT_A_LEAF` | `synthetic_blue (blue=0.936)` | **PASS** |
| **High-Frequency Checkerboard** | Synthetic pattern | $256 \times 256$ | 127.50 | **1,040,400.0** | 127.50 | `IMAGE_QUALITY_LOW` | `optical_quality_low (lap=1040400.0)` | **PASS** (Filtered by high threshold) |

---

## 4. Mathematical Clarification: Laplacian Variance vs. "Sensor Noise"

### 4.1. Definition of the Discrete 2D Laplacian
The Laplacian operator $\Delta$ calculates the sum of second partial derivatives of the luminance channel:
$$\Delta I(x, y) = \frac{\partial^2 I}{\partial x^2} + \frac{\partial^2 I}{\partial y^2} \approx I(x+1, y) + I(x-1, y) + I(x, y+1) + I(x, y-1) - 4I(x, y)$$
The variance of this response across all pixels is:
$$\text{Var}(\Delta I) = \frac{1}{N} \sum_{x, y} (\Delta I(x, y) - \mu_{\Delta})^2$$

### 4.2. Why High Laplacian Variance is NOT Proof of Sensor Noise
1. **Physical Meaning:** $\text{Var}(\Delta I)$ measures the intensity of high spatial frequency transitions in the image.
2. **Sources of High Laplacian Variance:**
   - Sharp, high-contrast edges (e.g., text, bar codes, checkerboards).
   - Finely detailed organic textures: dense venation networks, trichomes (plant hairs), serrated leaf margins, needle foliage (e.g. pine, rosemary).
   - High ISO digital sensor noise (salt-and-pepper noise, photon shot noise).
3. **Conclusion:** High Laplacian variance indicates *rapid intensity flux across adjacent pixels*. Claiming that $\text{Var}(\Delta I) > 15000$ constitutes proof of "sensor noise" is a category mistake. High-resolution macro photography of genuine sharp leaves with pronounced veins can reach high Laplacian values and risk false rejection.

---

## 5. Architectural Remediation Plan

To resolve the morphology and optical gate limitations:
1. **Contour Extraction:** Replace `img.size` with an automated leaf contour extractor:
   ```python
   # Recommended implementation
   gray = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2GRAY)
   _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
   contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
   if contours:
       largest = max(contours, key=cv2.contourArea)
       rect = cv2.minAreaRect(largest) # ((center_x, center_y), (width, height), angle)
       leaf_w, leaf_h = rect[1]
       leaf_aspect_ratio = max(leaf_w, leaf_h) / max(min(leaf_w, leaf_h), 1)
   ```
2. **Spectral Noise Separation:** Use frequency-domain analysis (Fourier Transform / 2D FFT) to distinguish uniform sensor noise from structured botanical edge details before rejecting based on high-frequency metrics.
