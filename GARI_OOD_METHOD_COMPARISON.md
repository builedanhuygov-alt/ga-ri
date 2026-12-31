# GARI — OUT-OF-DISTRIBUTION (OOD) DETECTION METHOD COMPARISON

**Project:** Gari AI Plant Disease Diagnosis  
**Target Architecture:** CPU-Only VPS / Free Cloud MicroVM  
**Budget Constraint:** Exactly 0 VND  
**Date:** 2026-11-21  

---

## 1. Context & Problem Statement

Gari's specialist models are small-footprint convolutional neural networks (`convnext_small`, ~94 MB each) running on CPU. Each specialist is trained exclusively on diseases of a single host plant species. 

When a user submits an image of an alien plant species (e.g. coffee leaf submitted under tomato), the model is operating **Out-Of-Distribution (OOD)** with respect to the species manifold. This report provides an in-depth mathematical, computational, and practical comparison of four OOD detection methodologies to determine the optimal strategy for Gari.

---

## 2. Comparative Evaluation Matrix

| Criterion | Method 1: Maximum Softmax Probability (MSP) | Method 2: Energy-Based OOD Detection | Method 3: Mahalanobis Feature-Space Distance | Method 4: Two-Stage Botanical Species Gate |
| :--- | :--- | :--- | :--- | :--- |
| **Mathematical Formulation** | $S_{\text{MSP}}(\mathbf{x}) = \max_i \frac{e^{z_i}}{\sum_j e^{z_j}}$ | $E(\mathbf{x}; T) = -T \log \sum_{i=1}^K e^{z_i / T}$ | $D_M^2(\mathbf{x}) = \min_c (\mathbf{h} - \boldsymbol{\mu}_c)^T \boldsymbol{\Sigma}^{-1} (\mathbf{h} - \boldsymbol{\mu}_c)$ | $P(\text{species} = c_{\text{decl}} \mid \mathbf{x}) \ge \tau_{\text{species}}$ |
| **Input Required** | Final logits $\mathbf{z}$ | Final logits $\mathbf{z}$ | Penultimate feature vector $\mathbf{h} \in \mathbb{R}^{768}$, class centroids $\boldsymbol{\mu}_c$, covariance $\boldsymbol{\Sigma}$ | Raw image $\mathbf{x} \in \mathbb{R}^{3 \times H \times W}$ |
| **Compute Overhead (CPU)** | **Negligible** (< 0.1 ms) | **Negligible** (< 0.1 ms) | **Moderate** (15-30 ms matrix vector multiply) | **High** (350-500 ms forward pass) |
| **RAM Footprint** | 0 MB additional | 0 MB additional | ~5-15 MB (storing $\boldsymbol{\mu}_c, \boldsymbol{\Sigma}^{-1}$ per model) | 90-120 MB (additional neural network) |
| **Offline Calibration Needs** | None (heuristic thresholds) | Moderate (requires tuning $T$ and $\tau_E$ per model) | High (requires full training feature extraction & inversion) | High (requires dataset & species training) |
| **Cross-Crop OOD Separation** | **Extremely Poor** (Suffers from softmax normalization) | **Marginal / Low** (Wide overlap between alien leaves and mild symptoms) | **Moderate to Good** (Directly measures feature embedding distance) | **Superior / Decisive** (Specifically trained on multi-species morphology) |
| **False Rejection Rate (FRR)** | High if $\tau > 0.60$ | High on atypical real disease stages | Moderate on noisy camera sensors | Low (leaves with heavy spots still retain species shape) |
| **Implementation Cost** | **0 VND** | **0 VND** | **0 VND** (if embeddings precomputed) | **0 VND** (open-source weights, e.g., MobileNetV4) |
| **Current Readiness in Gari** | **Implemented** (Used as basic uncertainty check) | **Prototype Ready** (Evaluated in cross-tests) | **Theoretical** (Requires feature dumps) | **Architectural Roadmap** |

---

## 3. Deep-Dive Method Analysis

### Method 1: Maximum Softmax Probability (MSP)
- **Concept:** Uses the highest softmax score as a confidence metric ($S_{\text{MSP}} \ge \tau$).
- **Strengths:** Zero extra computation. Logits are already computed during standard forward pass.
- **Why It Fails for Cross-Crop OOD:**
  Softmax is an exponential ratio:
  $$p_i = \frac{e^{z_i}}{\sum_{j=1}^K e^{z_j}}$$
  Even on an out-of-distribution image, deep CNN filters fire on edge gradients, color spots, or leaf veins. If one class happens to score $z_1 = 3.5$ and others score $z_{j \ne 1} = 1.0$, $p_1$ exceeds $75\%$. Empirical testing in `scratch/cross_test_specialists.py` proved that MSP gave **69.5% confidence to Tomato Septoria on a Coffee leaf** and **70.8% to Black Pepper Virus on a Tomato leaf**. MSP is completely ineffective as a botanical species gate.

### Method 2: Energy-Based OOD Detection (Liu et al., NeurIPS 2020)
- **Concept:** Replaces softmax with the negative log-partition function of the Helmholtz free energy:
  $$E(\mathbf{x}; T) = -T \log \sum_{i=1}^{K} e^{z_i / T}$$
  Unlike softmax, the energy score is non-normalized and preserves the absolute magnitude of logits. An image that aligns poorly with all weight vectors produces low logits, resulting in higher (less negative) energy.
- **Empirical Findings in Gari:**
  1. In-distribution tomato leaves have energy around $-7.5$ to $-5.0$.
  2. Alien leaves (coffee, rice) produced energy around $-4.3$ to $-2.5$.
  3. **The Class-Count Problem:** The sum $\sum_{i=1}^K e^{z_i}$ scales with the number of classes $K$. In a 10-class model (Tomato), $\log \sum e^{z_i}$ is naturally larger than in a 3-class model (Black Pepper).
  4. **The Overlap Problem:** Severe real disease lesions on in-distribution leaves often produce lower logits ($E \approx -4.0$), overlapping with foreign leaves ($E \approx -4.3$). Establishing a static threshold that eliminates alien leaves without rejecting genuine advanced disease cases is statistically impossible without a large annotated cross-crop validation set.

### Method 3: Feature-Space Mahalanobis Distance (Lee et al., NeurIPS 2018)
- **Concept:** Extracts the penultimate layer feature representation $\mathbf{h}(\mathbf{x}) \in \mathbb{R}^{768}$. Assumes class-conditional Gaussian distributions $\mathcal{N}(\boldsymbol{\mu}_c, \boldsymbol{\Sigma})$ for in-distribution data, and computes:
  $$D_M(\mathbf{x}) = \min_c \sqrt{(\mathbf{h}(\mathbf{x}) - \boldsymbol{\mu}_c)^T \boldsymbol{\Sigma}^{-1} (\mathbf{h}(\mathbf{x}) - \boldsymbol{\mu}_c)}$$
  If $D_M(\mathbf{x}) > \tau_M$, the sample is classified as OOD.
- **Strengths:** Substantially superior to logit-based methods because it operates in the representation space before the linear classifier compresses 768 dimensions down to $K$ classes.
- **Challenges on Free CPU Tier:**
  1. Requires computing and storing the inverted tied covariance matrix $\boldsymbol{\Sigma}^{-1} \in \mathbb{R}^{768 \times 768}$ for each specialist model.
  2. Inverting a $768 \times 768$ matrix requires either high-precision regularized Cholesky decomposition or pre-calculated PCA projection.
  3. Requires access to the original training sets of all 5 specialist models to extract clean training embeddings $\mathbf{h}_k$ to compute $\boldsymbol{\mu}_c$ and $\boldsymbol{\Sigma}$. In the current local workspace, only the compiled model weights (`model.safetensors`) exist; the raw training datasets are not present locally.

### Method 4: Two-Stage Botanical Plant Species Gate
- **Concept:** Decouple plant identification from disease diagnosis:
  ```mermaid
  flowchart LR
    A["Input Image"] --> B["Leaf Gate (HSV + Sharpness)"]
    B -->|Passed| C["Botanical Species Gate (Multi-crop CNN)"]
    C -->|Confirmed Species| D["Specialist Disease Model (ConvNeXt)"]
    C -->|Mismatch / Alien| E["Reject: CROP_MISMATCH_SUSPECTED"]
  ```
- **Strengths:** 
  1. Direct, explicit optimization: Solves the exact problem (species classification) rather than relying on mathematical proxies of logit uncertainty.
  2. Robustness to disease: A coffee leaf with heavy rust still has coffee leaf venation, leaf margins, and phyllotaxis.
- **Trade-offs:**
  1. Execution time: On a CPU-only VPS, running two CNN models in series increases latency from ~350 ms to ~700 ms.
  2. Memory footprint: Requires holding or hot-swapping two models within the 2.8 GB RAM constraint.

---

## 4. Architectural Synthesis & Recommendations

| Phase | Strategy | Technical Action | Cost |
| :--- | :--- | :--- | :--- |
| **Immediate (Current Branch)** | **Client-Enforced Gating + Heuristic Gate + Disclaimer** | 1. Mandatory client crop selection (no default crop fallback).<br>2. Ambiguous aliases blocked.<br>3. 38-class global distribution gate on `Model tong`.<br>4. Transparent metadata disclaimer on all diagnoses (`crop_verification_status: UNVERIFIED_HEURISTIC_PASS`). | **0 VND** |
| **Next Minor Release (v2026.2)** | **Energy-Based Sanity Check on Specialists** | Add an upper-bound energy filter ($E(\mathbf{x}) > \tau_{\text{severe}}$) to catch catastrophic noise without risking high False Rejection Rate. | **0 VND** |
| **Next Major Release (v2027.1)** | **Integrated Lightweight Species Classifier** | Deploy a quantized MobileNetV4 (~12 MB, ~45 ms CPU latency) trained on 50+ Vietnamese agricultural species as a mandatory Stage 1 Species Gate. | **0 VND** |
