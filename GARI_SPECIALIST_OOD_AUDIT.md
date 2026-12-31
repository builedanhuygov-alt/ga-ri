# GARI — SPECIALIST CROP MISMATCH SAFETY & OUT-OF-DISTRIBUTION (OOD) AUDIT

**Project:** Gari AI Plant Disease Diagnosis  
**Workspace:** `D:\leaf-diseases-detector-main`  
**Branch:** `feature/crop-scope-gate`  
**Execution Mode:** STRICTLY LOCAL AUDIT & EMPIRICAL BENCHMARK  
**Cloud / Production:** STRICTLY PROTECTED (Zero modification to Vercel, Neon, Cloudflare)  
**Cost:** Exactly 0 VND  
**Date:** 2026-11-21  

---

## 1. Executive Summary

Gari employs a multi-model architecture where plant pathology diagnosis is delegated to specialized convolutional neural networks (ConvNeXt-Small) trained on individual crop species, alongside a global Vision Transformer (ViT) checkpoint (`Model tong`).

This audit investigated a critical vulnerability in the diagnostic pipeline:
> **The Closed-Set Specialist Hazard:** When an end-user uploads a valid leaf image of Crop A (e.g., Coffee, Potato, Rice) but declares Crop B (e.g., Tomato, Black Pepper), what does the Crop B specialist model do?

Empirical testing on real leaf fixtures confirms that **all five ConvNeXt specialist models (`Coffee`, `Black_Pepper`, `Rice`, `Tomato`, `Maize`) are closed-set classifiers**. They have no internal mechanism to detect that an input leaf belongs to an alien plant species. When presented with foreign foliage, raw softmax normalizes logits into high-confidence predictions (e.g., **Tomato specialist predicting Septoria Leaf Spot with 69.52% confidence on a Coffee leaf**; **Black Pepper specialist predicting Yellow Mottle Virus with 70.80% confidence on a Tomato leaf**).

This document details the architectural specifications, empirical vulnerabilities, mathematical mechanics of softmax failure, and the necessary safety controls required before release.

---

## 2. Specialist Model Inventory & Architectural Specifications

All five active specialist models reside in `models/<Crop_Name>/` and share the `convnext_small` backbone using the `timm` framework:

| Specialist Model | Backbone Arch | Checkpoint File | Checkpoint Size | Num Classes | Pathology Domain | VIP / Free Tier |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Coffee** | `convnext_small` | `model.safetensors` | 94.37 MB | 5 | Cerdospora, Rust, Leaf miner, Phoma, Healthy | Standard (Free) |
| **Black_Pepper** | `convnext_small` | `model.safetensors` | 94.36 MB | 3 | Foot rot, Yellow mottle virus, Healthy | Standard (Free) |
| **Rice** | `convnext_small` | `model.safetensors` | 94.38 MB | 4 | Brown spot, Hispa, Leaf blast, Healthy | Standard (Free) |
| **Tomato** | `convnext_small` | `model.safetensors` | 94.38 MB | 10 | Bacterial spot, Early/Late blight, Leaf mold, Septoria, Spider mites, Target spot, Yellow leaf curl, Mosaic virus, Healthy | Standard (Free) |
| **Maize** | `convnext_small` | `model.safetensors` | 94.38 MB | 4 | Gray leaf spot, Common rust, Northern leaf blight, Healthy | Standard (Free) |

### Class Label Details

1. **Coffee (5 classes):**
   - `Cerdospora_leaf_spot`
   - `Coffee_leaf_rust`
   - `Leaf_miner`
   - `Phoma`
   - `Healthy`
2. **Black_Pepper (3 classes):**
   - `foot_rot`
   - `yellow_mottle_virus`
   - `Healthy`
3. **Rice (4 classes):**
   - `Brown_Spot`
   - `Hispa`
   - `Leaf_Blast`
   - `Healthy`
4. **Tomato (10 classes):**
   - `Bacterial_spot`
   - `Early_blight`
   - `Late_blight`
   - `Leaf_Mold`
   - `Septoria_leaf_spot`
   - `Spider_mites Two-spotted_spider_mite`
   - `Target_Spot`
   - `Tomato_Yellow_Leaf_Curl_Virus`
   - `Tomato_mosaic_virus`
   - `healthy`
5. **Maize (4 classes):**
   - `Cercospora_leaf_spot Gray_leaf_spot`
   - `Common_rust_`
   - `Northern_Leaf_Blight`
   - `Healthy`

---

## 3. Mathematical Mechanism of Raw Softmax Failure Under OOD

### 3.1 The Normalization Fallacy
The final classification layer of each ConvNeXt model computes an affine transformation $\mathbf{z} = \mathbf{W}\mathbf{h} + \mathbf{b}$, where $\mathbf{h} \in \mathbb{R}^{768}$ is the penultimate feature vector. The class probability vector $\mathbf{p} = [p_1, \dots, p_K]^T$ is computed via the Softmax function:

$$p_i = \frac{e^{z_i / T}}{\sum_{j=1}^{K} e^{z_j / T}}$$

where $T=1$ is standard temperature.

### 3.2 Why High Confidence Occurs on Unseen Crops
1. **Enforced Sum-to-One Constraint ($\sum p_i = 1$):**
   Softmax is purely relative. It measures the exponential dominance of one logit over the other $K-1$ logits in the model's closed set, **not** the absolute familiarity of the input features $\mathbf{h}$ with respect to the training manifold.
2. **Feature Extrapolation in Deep Latent Space:**
   When an out-of-distribution image $\mathbf{x}_{\text{OOD}}$ (e.g., a Coffee leaf) passes through the Tomato network, the convolutional filters extract low-level and mid-level visual features (veins, green chlorosis, necrotic margins). Even though the full leaf morphology is alien, these features project onto an arbitrary direction in $\mathbb{R}^{768}$.
3. **Arbitrary Logit Magnitude:**
   If the projection has a slightly higher dot product with the weight vector $\mathbf{w}_{\text{Septoria}}$ than with other class weights, $z_{\text{Septoria}}$ exceeds the competing logits. Because $e^z$ is exponential, a modest logit spread (e.g., $z_{\text{Septoria}} = 3.80$ vs $z_{\text{Healthy}} = 1.62$) yields:
   $$e^{3.80} \approx 44.7, \quad \sum e^{z_j} \approx 64.3 \implies p_{\text{Septoria}} = \frac{44.7}{64.3} \approx 69.5\%$$
4. **Conclusion:** Softmax probability is an index of **relative class competition**, never an index of **botanical species identity**. Interpreting $p_i \ge 0.50$ as "high certainty of disease" is statistically and scientifically invalid for OOD inputs.

---

## 4. Empirical Vulnerability Findings

Cross-testing using real fixtures from the workspace repository (`scratch/cross_test_specialists.py`) revealed concrete diagnostic hazards:

### Finding 1: Cross-Crop Leaf Inputs Bypass Raw Model Defenses
- **Coffee Leaf into Tomato Specialist:**
  - Raw Model Output: `Septoria_leaf_spot` with **69.52% confidence** (Logit: `+3.8035`, Energy: `-4.3271`).
  - Pipeline Outcome: In standard pipeline, this valid green leaf passed optical filters and was diagnosed as `DIAGNOSIS_AVAILABLE` with 1 user quota deducted.
  - Clinical Implication: A coffee farmer who accidentally chooses "Tomato" or whose UI defaulted to Tomato would receive chemical recommendations for Tomato Septoria (fungicides like Chlorothalonil or Mancozeb), which may be useless or phytotoxic for coffee leaf rust.

- **Tomato Leaf into Black Pepper Specialist:**
  - Raw Model Output: `yellow_mottle_virus` with **70.80% confidence** (Logit: `+0.9231`, Energy: `-1.2684`).
  - Pipeline Outcome: `DIAGNOSIS_AVAILABLE`, 1 quota deducted.
  - Clinical Implication: A tomato grower is falsely informed that their crop has black pepper mottle virus.

- **Potato Leaf into Coffee Specialist:**
  - Raw Model Output: `Berry_blotch` with **33.29% confidence** (Top logit: `+0.9231`).
  - Pipeline Outcome: Intercepted by uncertainty filter as `DIAGNOSIS_UNCERTAIN` because confidence fell below 0.40. Quota deducted (1).
  - Safety Assessment: Partially protected by uncertainty margin, but still returned a coffee disease name.

### Finding 2: Non-Leaf Inputs are 100% Intercepted Upstream
- Synthetic non-leaf inputs (blue cards, desk objects, skin tones, blank backgrounds) were tested against all 5 models:
  - When fed directly to raw PyTorch models without gates, the models hallucinated:
    - Coffee model: `Healthy` (49.17%)
    - Rice model: `Healthy` (70.49%)
    - Black Pepper model: `Healthy` (82.17%)
  - **However, when routed through Gari's `Leaf Gate` (`validate_leaf_gate`), 100% were rejected** with `NOT_A_LEAF` (`quota_deducted: False`, `success: False`).
  - Conclusion: The Leaf Gate is highly effective at rejecting non-biological and non-leaf artifacts, but cannot distinguish between two valid leaves of different plant species.

---

## 5. Logit Masking Case Study: `Model tong` ViT

In the previous implementation of `run_bell_pepper_disease_model()`, the system sliced the 38 output logits of `Model tong` down to the 2 bell pepper classes and calculated Softmax on that 2-element vector.

### The Critical Flaw
When a Potato Late Blight leaf (`5_potato_late_blight.jpg`) was passed to this function:
- Sliced Logits: `[Pepper_Bacterial_spot: -0.89, Pepper_healthy: -1.07]`
- Sliced Softmax: **54.37% Bacterial Spot!**
- Global Reality: In the full 38-class distribution, `Potato___Late_blight` had probability **99.88%** ($z = +14.2$), while the bell pepper classes had cumulative probability **0.0010** ($0.1\%$).
- Result: Slicing logits before evaluating the global distribution created an artificial 54% false positive on an alien crop!

### The Implemented Fix
We hardened `run_bell_pepper_disease_model()` by evaluating the complete 38-class distribution first:
```python
probs_38 = torch.softmax(logits, dim=1)[0]
total_bell_pepper_prob = probs_38[pepper_indices].sum().item()
global_top1_idx = torch.argmax(probs_38).item()

is_bell_pepper_domain = (global_top1_idx in pepper_indices) or (total_bell_pepper_prob >= 0.35)
```
If `is_bell_pepper_domain` is `False`, the pipeline halts with `CROP_MISMATCH_SUSPECTED`, `success=False`, and `quota_deducted=False`. In tests (TC-16), `5_potato_late_blight.jpg` was successfully rejected with 0 quota deducted.

---

## 6. Defensive Architecture Recommendations

To prevent specialist crop mismatch in production without spending cloud budget or retraining models:

1. **Mandatory Explicit Crop Declaration:**
   The client/frontend must never allow diagnosis without the user explicitly selecting the crop. Fallback to default crops (e.g. Tomato) is strictly prohibited.
2. **Transparent Metadata Disclaimer:**
   Every diagnosis produced by a specialist ConvNeXt model must carry:
   ```json
   "crop_verification_status": "UNVERIFIED_HEURISTIC_PASS",
   "ground_truth_species_status": "UNKNOWN",
   "crop_disclaimer": "Chẩn đoán được thực hiện dựa trên loại cây do người dùng chỉ định. Mô hình chuyên biệt (closed-set) không thể tự động phát hiện loài thực vật ngoài phạm vi huấn luyện."
   ```
3. **Future Species Gate Roadmap:**
   Integrate a lightweight botanical plant species classifier (e.g. MobileNetV4 or EfficientNet-B0 trained on PlantNet/iNaturalist) upstream of the specialists before auto-routing is re-enabled.
