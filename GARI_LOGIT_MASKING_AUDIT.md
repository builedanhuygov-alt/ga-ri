# GARI — CRITICAL AUDIT: MODEL TONG LOGIT MASKING

## 1. Executive Summary & Objective

This audit investigates the mathematical and architectural behavior of logit masking within `run_bell_pepper_disease_model()` in `gari_inference_engine.py`. Specifically, it assesses whether slicing logits down to bell pepper classes creates a false sense of certainty on Out-Of-Distribution (OOD) images, and evaluates the implementation of independent OOD verification.

---

## 2. Mathematical Audit of Logit Slicing

### 2.1. The Legacy Implementation Vulnerability
In `Model tong` (38-class ViT-Base checkpoint, PlantVillage dataset), a forward pass produces a 38-dimensional logit vector $\mathbf{z} \in \mathbb{R}^{38}$.

In the legacy implementation:
```python
chili_indices = [i for i, c in enumerate(entry.classes) if "pepper" in c.lower()]
chili_logits = logits[0, chili_indices] # shape (2,)
chili_probs = torch.softmax(chili_logits, dim=0)
```
The two indices corresponding to bell pepper are:
- Index 18: `Pepper,_bell___Bacterial_spot`
- Index 19: `Pepper,_bell___healthy`

### 2.2. Mathematical Breakdown of the Trap
Let $\mathbf{z} = [z_0, z_1, \dots, z_{37}]$.
When an OOD leaf (e.g. Potato with Late Blight, `potato_late_blight.jpg`) is fed into the network:
- True model logit for `Potato___Late_blight` ($z_{21}$): **+7.3831** (Probability across 38 classes: **98.10%**).
- Bell pepper logits ($z_{18}, z_{19}$): **-0.1590** and **-0.3343**.

When Softmax is applied **after** slicing only on $[z_{18}, z_{19}]$:
$$P(\text{Bacterial\_spot}) = \frac{e^{-0.1590}}{e^{-0.1590} + e^{-0.3343}} = \frac{0.8530}{0.8530 + 0.7158} = \frac{0.8530}{1.5688} \approx 54.37\%$$
$$P(\text{healthy}) = \frac{e^{-0.3343}}{e^{-0.1590} + e^{-0.3343}} = \frac{0.7158}{1.5688} \approx 45.63\%$$

**Catastrophic Consequence**:
Even though the true probability of bell pepper classes was less than **0.1%** ($P(z_{18}) + P(z_{19}) = 0.000957$), the localized 2-class Softmax normalized the sum to 100%, reporting **54.37% confidence for Bell Pepper Bacterial Spot**!
Any non-bell-pepper leaf (potato, coffee, black pepper, corn, or synthetic green noise) was mathematically forced into either `Bacterial_spot` or `healthy`.

---

## 3. Empirical Test Evidence

### Experiment 1: Synthetic Green Background Image
- Input: Uniform green RGB patch `(40, 150, 40)`.
- Global 38-class distribution:
  - Top 1: `Soybean___healthy` (logit = +0.8112, prob = 5.82%)
  - Bell pepper classes: Rank 28 ($z_{18} = -0.0600$, prob = 2.44%) and Rank 31 ($z_{19} = -0.1192$, prob = 2.30%).
- Masked Output:
  - `Pepper,_bell___Bacterial_spot`: **51.48%**
  - `Pepper,_bell___healthy`: **48.52%**

### Experiment 2: Real Potato Late Blight Image (`test_fixtures_colab/potato_late_blight.jpg`)
- Global 38-class distribution:
  - Class 21: `Potato___Late_blight` $\rightarrow$ logit = **+7.3831**, prob = **98.10%**
  - Class 18: `Pepper,_bell___Bacterial_spot` $\rightarrow$ logit = **-0.1590**, prob = **0.052%**
  - Class 19: `Pepper,_bell___healthy` $\rightarrow$ logit = **-0.3343**, prob = **0.044%**
  - Total Bell Pepper Probability: **0.096%**
- Legacy Masked Output:
  - Output: `Pepper,_bell___Bacterial_spot` (**54.37%**) $\rightarrow$ **FALSE POSITIVE**.

### Experiment 3: Real Bell Pepper Bacterial Spot Image (`test_fixtures_colab/pepper_bacterial_spot.jpg`)
- Global 38-class distribution:
  - Class 18: `Pepper,_bell___Bacterial_spot` $\rightarrow$ logit = **+7.4553**, prob = **98.29%**
  - Class 19: `Pepper,_bell___healthy` $\rightarrow$ logit = **+0.2911**, prob = **0.08%**
  - Total Bell Pepper Probability: **98.37%**

---

## 4. Controlled Remediation Implementation

To eliminate the masking trap, `run_bell_pepper_disease_model()` was hardened with an independent Out-Of-Distribution (OOD) Gate based on full 38-class distribution metrics:

### 4.1. The OOD Verification Algorithm:
1. Full 38-class Softmax is calculated: $\mathbf{p} = \text{Softmax}(\mathbf{z}_{38})$.
2. The cumulative probability mass for bell pepper is measured:
   $$P_{\text{bell}} = \sum_{i \in \text{chili\_indices}} p_i$$
3. The global top-1 predicted class is retrieved:
   $$c^* = \arg\max_{i} p_i$$
4. Domain membership condition:
   $$\text{is\_bell\_pepper\_domain} = (c^* \in \text{chili\_indices}) \lor (P_{\text{bell}} \ge 0.35)$$
5. If $\text{is\_bell\_pepper\_domain}$ is `False`, the output flags `is_ood = True`.

### 4.2. Action in `predict()` Pipeline:
When `diag_res["is_ood"] == True`:
- Halts diagnostic execution immediately.
- Sets `validation_state = STATE_CROP_MISMATCH_SUSPECTED`.
- Sets `success = False` and `quota_deducted = False`.
- Returns an explicit message indicating the detected species conflict:
  *"Mô hình phát hiện đặc điểm ảnh tương đồng với loài khác (Potato___Late_blight, xác suất ớt chuông chỉ đạt 0.1%)."*

---

## 5. Audit Invariants & Regression Test Results

| Test Scenario | Input Crop | Input Image | True Species | Output Validation State | Quota Deducted | Result |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **TC-16** | `bell_pepper` | `potato_late_blight.jpg` | Potato | `CROP_MISMATCH_SUSPECTED` | `False` | **PASS (OOD Blocked)** |
| **TC-17** | `bell_pepper` | `pepper_bacterial_spot.jpg` | Bell Pepper | `DIAGNOSIS_AVAILABLE` | `True` | **PASS (Genuine Diagnosed)** |

Raw logits and the top-5 global classes are now preserved and returned in `ood_details` and `raw_logits` for observability.
