# GARI — PRE/POST OPTIMIZATION PREDICTION PARITY VERIFICATION
**Audit Date:** 2026-11-20  
**Baseline Git Source:** Commit `e3e704332196118916117738e17e45e50d05fe60` (`git show HEAD:gari_inference_engine.py`)  
**Optimized Engine Source:** Working tree `gari_inference_engine.py` (with LRU slot eviction callback)  
**Evidence Source:** [parity_verification_results.json](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/evidence/parity_verification_results.json) | [GARI_PARITY_RAW_FLOAT32.csv](file:///d:/leaf-diseases-detector-main/GARI_PARITY_RAW_FLOAT32.csv) | [GARI_RAW_NPY/](file:///d:/leaf-diseases-detector-main/GARI_RAW_NPY/)

---

## 1. Executive Summary & Code Identity

This audit formally verifies the true nature of the baseline and optimized codebases to prevent misleading claims regarding accuracy preservation:

1. **Git Commit Baseline:** `HEAD` commit `e3e704332196118916117738e17e45e50d05fe60` (Author: builedanhuygov-alt, Date: 2026-11-17).
2. **Working-Tree Optimization:** Uncommitted working tree modifications applied to `gari_inference_engine.py` and `gari_model_lifecycle.py`.
3. **Forensic Code Diff Analysis:**
   - Pre-optimization baseline configured `MAX_CACHED_MODELS = 3`, `MODEL_IDLE_TIMEOUT = 300s`, and retained duplicate strong references `self.cache[actual_id]["model"] = net`.
   - Post-optimization code configured `MAX_CACHED_MODELS = 1`, `MODEL_IDLE_TIMEOUT = 120s`, attached `unload_callback = self._on_model_unloaded`, and removed the strong model reference from `self.cache`.
   - **Neural Computation Graph:** Identical bit-for-bit (`_build_model_architecture`, `_load_weights`, `_build_preprocessor`, and forward evaluation `net(tensor)` are 100% identical).

> [!IMPORTANT]
> **Nature of Optimization:** The 3GB RAM optimization was strictly an **in-memory process lifecycle and cache eviction** optimization. It did NOT involve model quantization (FP16/INT8), pruning, or weight re-training. Therefore, the observed parity difference ($\Delta = 0.0$) proves that lifecycle management did not alter the PyTorch forward pass, but it does NOT represent a test of model compression tolerance.

---

## 2. Quantitative Numerical Parity Results

Both engines were evaluated side-by-side using identical weight files, identical transforms, and identical fixture SHA-256 hashes across 5 benchmark agricultural crops:

| Fixture | Crop | Baseline Top-1 (Float32 Conf) | Optimized Top-1 (Float32 Conf) | $\Delta_{\text{logit}}^{\max}$ | $\Delta_{\text{prob}}^{\max}$ | Exact Bit Parity |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| `tests/fixtures/test_leaf.jpg` | Tomato | Healthy (`0.491687983`) | Healthy (`0.491687983`) | 0.000000000 | 0.000000000 | **TRUE** |
| `tests/fixtures/test_leaf.jpg` | Coffee | Healthy (`0.630813360`) | Healthy (`0.630813360`) | 0.000000000 | 0.000000000 | **TRUE** |
| `tests/fixtures/test_leaf.jpg` | Black_Pepper | Healthy (`0.821651340`) | Healthy (`0.821651340`) | 0.000000000 | 0.000000000 | **TRUE** |
| `tests/fixtures/test_leaf.jpg` | Rice | Healthy (`0.704916239`) | Healthy (`0.704916239`) | 0.000000000 | 0.000000000 | **TRUE** |
| `tests/fixtures/test_leaf.jpg` | Maize | Healthy (`0.329614133`) | Healthy (`0.329614133`) | 0.000000000 | 0.000000000 | **TRUE** |
| `test_leaf.jpg` | Tomato | Bacterial Spot (`0.953206360`) | Bacterial Spot (`0.953206360`) | 0.000000000 | 0.000000000 | **TRUE** |
| `test_leaf.jpg` | Coffee | Healthy (`0.713655531`) | Healthy (`0.713655531`) | 0.000000000 | 0.000000000 | **TRUE** |
| `test_leaf.jpg` | Black_Pepper | Healthy (`0.762200773`) | Healthy (`0.762200773`) | 0.000000000 | 0.000000000 | **TRUE** |
| `test_leaf.jpg` | Rice | Brown Spot (`0.271748185`) | Brown Spot (`0.271748185`) | 0.000000000 | 0.000000000 | **TRUE** |
| `test_leaf.jpg` | Maize | Holcus Leaf Spot (`0.491096109`) | Holcus Leaf Spot (`0.491096109`) | 0.000000000 | 0.000000000 | **TRUE** |

- **Top-1 Agreement:** 10 / 10 ($100.00\%$).
- **Top-5 Agreement:** 10 / 10 ($100.00\%$).
- **Max Absolute Logit Divergence:** $0.000000000$.

---

## 3. Binary Tensor & Exact Float32 Validation

- **CSV Raw Storage:** [GARI_PARITY_RAW_FLOAT32.csv](file:///d:/leaf-diseases-detector-main/GARI_PARITY_RAW_FLOAT32.csv) stores logits with round-trip `%.9g` precision.
- **NPY Binary Tensor Verification:** All 10 corresponding `.npy` files in [GARI_RAW_NPY/](file:///d:/leaf-diseases-detector-main/GARI_RAW_NPY/) were loaded and compared against the CSV values. Max absolute difference: `0.0`.

---

## 4. Final Determination

| Criterion | Evidence Reference | Test Method | Actual Result | Limitation | Status |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **Inference Parity** | `scratch/true_prepost_parity_results.json` | Direct side-by-side execution | $\Delta_{\text{logit}} = 0.000$, $\Delta_{\text{prob}} = 0.000$ | Confirms zero forward-pass tampering; not a quantization test | **PASS** |
| **NPY Tensor Match** | `GARI_RAW_NPY/*.npy` | NumPy binary vs CSV diff | Max diff = 0.0 across 10 tensors | Bit-for-bit exact | **PASS** |
| **Fixture Verification** | File hashes | SHA-256 binary hashing | Both fixtures match canonical SHA-256 | Distinct synthetic vs real photos | **PASS** |
