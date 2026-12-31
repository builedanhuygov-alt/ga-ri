# GARI — NEXT RELEASE READINESS & FINAL AUDIT GATE

**Project:** Gari AI Plant Disease Diagnosis  
**Workspace:** `D:\leaf-diseases-detector-main`  
**Branch:** `feature/crop-scope-gate`  
**Evaluation Mode:** INDEPENDENT AUDIT & RELEASE GATEWAY  
**Budget:** Exactly 0 VND  
**Date:** 2026-11-21  

---

## 1. Overall Release Readiness Verdict

### Overall Status: **PASS WITH LIMITATIONS**

The `feature/crop-scope-gate` branch has successfully resolved the most critical architectural flaws identified in previous audits:
1. Slicing logits on `Model tong` has been hardened with a 38-class global distribution check, eliminating false positives on non-target crops.
2. The Crop Scope Gate strictly rejects ambiguous aliases (`pepper`), missing crop selections, and unsupported crops (`durian`, `potato`) with zero quota deducted.
3. The Leaf Gate reliably intercepts non-leaf images and low-quality captures with 100% precision.
4. Quota deduction is strictly atomic, idempotent, and protected against race conditions, retries, and mid-inference timeouts.

**The Limitation:**
All 5 specialist ConvNeXt models are **closed-set classifiers**. If a user explicitly selects Crop A (e.g. Tomato) but uploads a genuine leaf of Crop B (e.g. Coffee), the specialist cannot detect the species mismatch and will output a high-confidence tomato disease. This cannot be solved by post-hoc softmax calibration or simple thresholding. Production deployment is approved **only** under the strict condition that all diagnoses include transparent metadata disclaimers stating that the diagnosis assumes the user-declared crop species.

---

## 2. Component-by-Component Readiness Classification

| Component / Subsystem | Status Classification | Evidence & Operational Findings |
| :--- | :---: | :--- |
| **Leaf Gate (`validate_leaf_gate`)** | **PASS** | 100% rejection rate on non-leaf fixtures (synthetic cards, skin tones, furniture) and low-quality optical captures. 0 quota lost. |
| **Crop Scope Gate (`resolve_canonical_crop`)** | **PASS** | Prevents automatic model fallback. Blocks ambiguous inputs (`pepper`), unsupported crops (`durian`, `potato`, `chili`), and missing declarations across all API endpoints. |
| **`Model tong` Bell Pepper OOD Gate** | **PASS** | Replaced vulnerable 2-class logit masking with 38-class global distribution evaluation. Rejects Potato Late Blight leaves with `CROP_MISMATCH_SUSPECTED` and 0 quota deducted. |
| **Idempotency & Concurrency (`gari_idempotency`)** | **PASS** | 7/7 tests passed. In-flight duplicates blocked, RFC 9110 mismatch handled, atomic quota deduction + completion in single transaction, zero quota lost on failure. |
| **Database Isolation & Safety** | **PASS** | Strict WAL-mode local SQLite boundary. Zero connections or writes to Neon production PostgreSQL. Zero schema drift on production. |
| **Specialist ConvNeXt Cross-Crop Rejection** | <span style="color:orange">**PASS WITH LIMITATIONS**</span> | Closed-set ConvNeXt backbones output high confidence (up to 70.8%) on alien leaves. Mitigated via client-enforced crop selection, heuristic morphology verification, and explicit metadata disclaimers. |
| **Two-Stage Multi-Species Classifier** | <span style="color:blue">**NOT TESTED (ROADMAP)**</span> | Requires training/importing a dedicated 50+ species botanical classifier. Deferred to future minor release due to 0 VND budget constraint. |
| **Hardware / Memory Budget (< 2.8 GB RSS)** | **PASS** | LRU eviction ensures only 1 active model in RAM at any time. Memory usage peaked at ~959 MB during ViT evaluation, well below 2.8 GB threshold. |

---

## 3. Direct Answers to the 7 Mandatory Evaluation Criteria

### Criterion 1: Kiến trúc và tập lớp của từng specialist ConvNeXt
- **Coffee:** 5 classes (Cerdospora, Rust, Leaf miner, Phoma, Healthy). Checkpoint size: 94.37 MB.
- **Black Pepper:** 3 classes (Foot rot, Yellow mottle virus, Healthy). Checkpoint size: 94.36 MB.
- **Rice:** 4 classes (Brown spot, Hispa, Leaf blast, Healthy). Checkpoint size: 94.38 MB.
- **Tomato:** 10 classes (Bacterial spot, Early blight, Late blight, Leaf mold, Septoria, Spider mites, Target spot, Yellow leaf curl, Mosaic virus, Healthy). Checkpoint size: 94.38 MB.
- **Maize:** 4 classes (Gray leaf spot, Common rust, Northern leaf blight, Healthy). Checkpoint size: 94.38 MB.
- All models use `convnext_small` backbone (`timm` framework) with 224x224 input resolution.

### Criterion 2: Cơ chế xử lý ảnh ngoài phân phối (OOD) hiện tại
- **Raw PyTorch Checkpoint:** **Zero internal OOD handling.** The models compute a standard linear layer followed by Softmax over their respective $K$ classes.
- **Gari Pipeline Layer:**
  - Upstream: `Leaf Gate` intercepts non-leaf and optical defects.
  - Crop Scope Gate: Ensures only designated priority crops reach their respective specialists.
  - Heuristic Morphology Verifier: Inspects color/luminance heuristics and transparently tags results with `UNVERIFIED_HEURISTIC_PASS`.
  - Downstream: Uncertainty margin flags predictions where confidence < 0.40 or margin < 0.10.

### Criterion 3: Khả năng model trả kết quả có độ tin cậy cao cho ảnh sai loài
- **CONFIRMED EMPIRICALLY:** When a valid leaf of an alien species enters a specialist, the model **can and does output high-confidence predictions**:
  - Coffee leaf into Tomato specialist $\rightarrow$ **69.52% Septoria Leaf Spot**.
  - Tomato leaf into Black Pepper specialist $\rightarrow$ **70.80% Yellow Mottle Virus**.
- This occurs because deep feature extractors find localized patterns (veins, spots, margins) that match one of the closed classes better than the others.

### Criterion 4: Raw Softmax có đang bị hiểu nhầm thành xác suất đúng thực tế không?
- **YES.** Softmax is mathematically defined as:
  $$p_i = \frac{e^{z_i}}{\sum_{j=1}^K e^{z_j}}$$
  It measures **relative class dominance within a closed set**, not the joint probability of the image belonging to the target species and having the disease. Slicing logits or relying on raw softmax on unverified species creates a false illusion of certainty.

### Criterion 5: Đánh giá 4 phương pháp OOD (MSP, Energy, Mahalanobis, Multi-species)
- **MSP:** Ineffective for cross-crop OOD due to softmax exponentiation.
- **Energy Score:** Non-normalized and better correlated with feature density, but wide threshold overlap between alien leaves and severe real disease lesions prevents a clean static cutoff without high false rejection rates.
- **Mahalanobis Feature Distance:** Statistically sound, but requires extracting all training set embeddings and inverting high-dimensional covariance matrices (not possible without original training data).
- **Two-Stage Multi-Species Classifier:** The only definitive solution that directly solves the botanical classification problem. Recommended for v2027.1 roadmap.

### Criterion 6: Concurrency, Quota, và Idempotency Boundary
- All 7 concurrency tests passed:
  - In-flight requests safely blocked (`IN_PROGRESS`).
  - Mismatched payload hashes rejected (RFC 9110 `PAYLOAD_MISMATCH`).
  - Quota deduction and diagnosis saving committed in a **single atomic SQLite transaction**.
  - Mid-inference crashes or timeouts mark `FAILED` with `quota_deducted: False` (0 quota lost).
  - Complete isolation between local disk SQLite (`database/gari.db`) and remote Neon production.

### Criterion 7: Khuyến nghị phát hành (Release Recommendations)
1. **Approve merge of `feature/crop-scope-gate`** to staging/main.
2. **Do NOT enable automatic crop detection via ViT in production** until a dedicated botanical species classifier is integrated.
3. **Enforce client-side mandatory crop selection**: Require farmers to pick the crop from the dropdown before camera capture or upload.
4. **Attach clear diagnostic disclaimers** to all API responses informing users that diagnosis accuracy relies on the correctly selected crop species.
