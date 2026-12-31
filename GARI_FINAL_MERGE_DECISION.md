# GARI — FINAL MERGE DECISION & RELEASE READINESS REPORT

**Project:** Gari — AI Plant Disease Diagnosis  
**Workspace:** `D:\leaf-diseases-detector-main`  
**Branch:** `feature/crop-scope-gate`  
**Audit Completion Date:** 2026-11-22  
**Final Decision Authority:** Antigravity Independent Safety Auditor  
**Budget Expended:** Exactly 0 VND  
**Target Environment:** Local Branch Validation (Production Protected)  

---

## 1. Definitive Verdict

$$\mathbf{VERDICT: \quad PASS \ WITH \ LIMITATIONS}$$

The `feature/crop-scope-gate` branch has successfully passed all 26 automated regression and integration tests, successfully prevents known catastrophic cross-crop leakage (Tomato into Black Pepper, Potato into Maize), strictly guarantees zero quota deduction on all rejected/unverified requests, and cleanly separates the 9 diagnosis lifecycle states.

However, the branch **CANNOT** be awarded an unconditional `PASS` due to fundamental architectural limitations in its out-of-distribution (OOD) verification mechanisms and morphological estimators.

---

## 2. Evidence-Based Justification for "PASS WITH LIMITATIONS"

### 2.1. Why It Passes (Success Criteria Met)
1. **Critical Cross-Crop Interception Works:**
   - A Tomato leaf submitted under `black_pepper` is intercepted before specialist execution ($P(\text{Tomato}) = 98.65\% \ge 50\%$).
   - A Potato leaf submitted under `maize` is intercepted before specialist execution ($P(\text{Corn}) = 0.23\% < 15\%$).
   - General non-leaf images (`5_non_leaf.jpg`) are intercepted at Gate 1 (`NOT_A_LEAF`).
   - Blurry and underexposed images are intercepted at Gate 1 (`IMAGE_QUALITY_LOW`).
2. **Quota & Billing Protection is Absolute:**
   - Across all rejection states (`NOT_A_LEAF`, `IMAGE_QUALITY_LOW`, `CROP_UNCONFIRMED`, `UNSUPPORTED_CROP`, `CROP_MISMATCH_SUSPECTED`, and uncertain unverified predictions), the API strictly sets `quota_deducted: false`.
   - The user turn count is preserved ($q_{\text{change}} = 0$).
   - Idempotent request replays correctly return cached rejections with 0 quota deduction.
3. **API Contract & Sanitization are Strict:**
   - In all rejection states, `disease_id` and `disease_name_vi` are strictly set to `null`.
   - Treatment recommendations, symptoms, and causes are suppressed.
   - Frontend properly routes to failure and warning cards (`#leafValidationFailureCard`, `#infoNoticeCard`) without exposing false diagnosis cards.
4. **Zero Production Risk:**
   - Exactly 0 VND spent.
   - No production deployment, no Vercel changes, no Neon database writes, no Cloudflare changes, and no checkpoint modifications were performed.

### 2.2. The Limitations (Why Unconditional PASS is Denied)
1. **Model tong Cannot Verify Non-PlantVillage Crops:**
   - Model tong (ViT-Base) is trained on 38 PlantVillage classes covering 14 crops.
   - Major commercial crops in Vietnam—specifically **Coffee, Rice, Black Pepper, Durian, and Chili**—are completely absent from PlantVillage.
   - For these crops, Model tong target probability is mathematically $0.00\%$. The negative alien filter cannot confirm whether a leaf is genuinely Coffee or Rice; it can only confirm that it is not Tomato or Maize.
2. **Specialist Models are Closed-Set Classifiers:**
   - Specialist ConvNeXt models output a softmax probability vector over their trained disease classes.
   - Closed-set neural networks are prone to overconfidence on alien inputs. As proven in `GARI_SPECIALIST_OOD_AUDIT.md`, Coffee leaves fed to the Tomato specialist produce $69.52\%$ confidence, easily bypassing the 40% confidence floor.
   - The system must rely on user honesty or a future open-set botanical classifier.
3. **Morphology Aspect Ratio Uses Canvas Dimensions:**
   - In `gari_crop_registry.py:473`, `aspect_ratio` is calculated from `img.size` ($W_{\text{image}}, H_{\text{image}}$), not from the segmented leaf contour.
   - A genuine elongated rice blade photographed in square crop ($1:1$, $512 \times 512$) has aspect ratio $1.00 < 1.25$ and is **always falsely rejected** as `BOTANICAL_SHAPE_MISMATCH`.
4. **Heuristic Thresholds Lack ROC/PR Calibration:**
   - Thresholds ($15\%$ target crop, $50\%$ tomato, $40\%$ confidence, $0.10$ margin, $15000.0$ Laplacian) are engineered heuristics, not statistically calibrated points on an empirical ROC/PR curve.

---

## 3. Deployment Safety Limitations & Conditions

Because this verdict is **PASS WITH LIMITATIONS**, deployment to any staging or production environment must adhere to the following strict operational boundaries:

### Operational Boundary 1: Prominent UI Transparency
The frontend must maintain the unverified species disclaimer banner:
> **"Lưu ý: Chẩn đoán dựa trên loại cây do người dùng chỉ định. Mô hình chuyên biệt (closed-set) chưa qua bộ phân loại loài thực vật độc lập."**

The system must never claim that a diagnosis on Coffee, Rice, or Black Pepper is "botanically verified by AI".

### Operational Boundary 2: Aspect Ratio Warning for Rice Farmers
Until the contour extraction fix is applied, the UI instructions for Rice diagnosis must warn users:
> **"Vui lòng chụp ảnh lá lúa theo chiều dọc hoặc ngang tự nhiên. Tránh cắt ảnh thành khung vuông (1:1) để hệ thống nhận diện đúng phiến lá."**

---

## 4. Remediation Roadmap: How to Lift Limitations

To achieve an unconditional **PASS** for subsequent production releases, the engineering team must complete the following four milestones:

```mermaid
flowchart TD
    M1["Milestone 1: Contour-Based Morphology<br>(Replace img.size with cv2.minAreaRect)"] --> M2["Milestone 2: Independent Plant Classifier<br>(Deploy lightweight Pl@ntNet/GBIF model)"]
    M2 --> M3["Milestone 3: Energy-Based OOD Scoring<br>(Replace Softmax threshold with E(x) logit energy)"]
    M3 --> M4["Milestone 4: Empirical ROC Calibration<br>(Calibrate thresholds on 500+ field fixtures/crop)"]
    M4 --> PASS["UNCONDITIONAL PASS & MERGE TO MAIN"]
```

1. **Milestone 1 (Botanical Contour Extraction):**
   - Extract leaf contours using Otsu thresholding or a lightweight UNet mask before calculating aspect ratios.
2. **Milestone 2 (Independent Plant Species Classifier):**
   - Introduce an open-world plant classifier (e.g., MobileNet trained on GBIF or Pl@ntNet flora) as Gate 2 to verify that the plant in the photo actually matches the selected crop.
3. **Milestone 3 (Energy-Based OOD Detection):**
   - Implement logit-based energy scoring ($E(x) = -T \log \sum e^{z_i / T}$) in specialist ConvNeXt models to reject OOD images even when softmax confidence is high.
4. **Milestone 4 (Statistical ROC Calibration):**
   - Construct a multi-crop field validation dataset with 500+ verified images per target crop and plot ROC/PR curves to establish calibrated threshold values at a maximum 5% False Acceptance Rate.

---

## 5. Final Sign-off

- **Branch:** `feature/crop-scope-gate`
- **Integrity Status:** All tests passing (26/26). No regressions detected.
- **Merge Recommendation:** **Approved for integration into staging/preview**, subject to the operational boundaries documented in Section 3. Direct unmonitored release to production without disclaimers is **NOT recommended**.
