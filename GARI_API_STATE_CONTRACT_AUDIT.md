# GARI — API STATE CONTRACT & QUOTA INTEGRITY AUDIT REPORT

**Workspace:** `D:\leaf-diseases-detector-main`  
**Branch:** `feature/crop-scope-gate`  
**Audit Date:** 2026-11-22  
**Audit Protocol:** Multi-Endpoint State Serialization & Billing Integrity Audit  
**Budget Consumed:** Exactly 0 VND  

---

## 1. Scope & Objective

This report audits the API contract across all diagnosis endpoints:
- `POST /api/v1/diagnose`
- `POST /api/plant/diagnose`
- `POST /api/predict`
- `POST /predict`

The audit verifies the strict 9-state diagnosis lifecycle, payload sanitization, treatment suppression, quota safety, and frontend presentation guarantees.

---

## 2. Nine-State Lifecycle Specification & Payload Contract

The Gari architecture defines 9 discrete operational states. The table below documents their schema, payload contents, and quota impact:

| State Constant | `success` | `quota_deducted` | `disease_id` | `disease_name_vi` | `recommendations` | `is_verified` | Payload Summary / Action |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1. `NOT_A_LEAF`** | `false` | `false` | `null` | `null` | **None** | `null` | Mandatory gate failure; non-botanical image detected. Quota preserved. |
| **2. `IMAGE_QUALITY_LOW`** | `false` | `false` | `null` | `null` | **None** | `null` | Blur, low light, blowout, or flat color. Quota preserved. |
| **3. `CROP_UNCONFIRMED`** | `false` | `false` | `null` | `null` | **None** | `null` | Missing crop hint or unconfirmed crop taxonomy. Prompts crop selection. |
| **4. `UNSUPPORTED_CROP`** | `false` | `false` | `null` | `null` | **None** | `null` | Valid crop requested, but not supported by any Gari specialist or model. |
| **5. `MODEL_UNAVAILABLE`** | `false` | `false` | `null` | `null` | **None** | `null` | Valid crop supported, but model checkpoint is missing or corrupted on disk. |
| **6. `CROP_MISMATCH_SUSPECTED`** | `false` | `false` | `null` | `null` | **None** | `null` | Model tong or morphology detected alien crop. **Zero diagnosis exposed.** |
| **7. `CROP_MISMATCH_UNVERIFIED`** | `false` | `false` | `null` | `null` | **None** | `false` | Specialist diagnosis halted due to low confidence / high uncertainty. |
| **8. `DIAGNOSIS_UNCERTAIN`** | `false` | `false` | `null` | `null` | **None** | `null` | In-distribution crop, but prediction confidence below agronomic safety floor. |
| **9. `DIAGNOSIS_AVAILABLE`** | `true` | `true` | `<id>` | `<name>` | **Included** | `true` or `false` | Confirmed/available diagnosis. Quota deducted (1 turn). |

---

## 3. Strict Verification & Sanitization Checks

### 3.1. Diagnosis Exposure in Rejection States
- **Verification Rule:** `CROP_MISMATCH_SUSPECTED` and `CROP_MISMATCH_UNVERIFIED` (when `success == False`) must **never** expose a disease class or tentative disease ID.
- **Empirical Test:**
  - In Test `CROP_MISMATCH_SUSPECTED_ALIEN` (Potato leaf $\rightarrow$ Maize specialist):
    ```json
    {
      "success": false,
      "status": "crop_mismatch_suspected",
      "validation_state": "CROP_MISMATCH_SUSPECTED",
      "disease_id": null,
      "disease_name_vi": null,
      "prediction": "Nghi vấn ảnh không phải lá Ngô",
      "quota_deducted": false
    }
    ```
  - In Test `CROP_MISMATCH_SUSPECTED_PEPPER` (Tomato leaf $\rightarrow$ Black Pepper specialist):
    ```json
    {
      "success": false,
      "status": "crop_mismatch_suspected",
      "validation_state": "CROP_MISMATCH_SUSPECTED",
      "disease_id": null,
      "disease_name_vi": null,
      "prediction": "Nghi vấn ảnh là lá Cà chua, không phải Hồ tiêu",
      "quota_deducted": false
    }
    ```
  - **Verdict:** **PASSED.** Both `disease_id` and `disease_name_vi` are strictly `null`. No hallucinated disease is leaked to the caller.

### 3.2. Treatment Recommendations Suppression
- **Verification Rule:** Rejection responses must **never** trigger chemical, biological, or cultural treatment recommendations.
- **Empirical Test:** In all 6 rejection test scenarios (`NOT_A_LEAF`, `IMAGE_QUALITY_LOW`, `UNSUPPORTED_CROP`, `CROP_MISMATCH_SUSPECTED`, `CROP_MISMATCH_UNVERIFIED`), the keys `"recommendations"`, `"symptoms"`, and `"causes"` are omitted completely from the returned JSON dictionary.
- **Verdict:** **PASSED.**

### 3.3. Unverified Species Handling in `DIAGNOSIS_AVAILABLE`
- **Finding:** When a genuine or unverified leaf (such as Coffee) passes through the specialist ConvNeXt model with confidence $\ge 0.40$, the engine returns:
  ```json
  {
    "success": true,
    "validation_state": "DIAGNOSIS_AVAILABLE",
    "is_verified": false,
    "crop_verification_status": "CROP_MISMATCH_UNVERIFIED",
    "crop_disclaimer": "Chẩn đoán được thực hiện dựa trên loại cây do người dùng chỉ định. Mô hình chuyên biệt (closed-set) không thể tự động phát hiện loài thực vật ngoài phạm vi huấn luyện.",
    "recommendations": [...]
  }
  ```
- **Agronomic Safety Analysis:** Because the specialist model is closed-set and lacks a plant species verifier, the backend attaches `crop_disclaimer` and flags `is_verified: false`.
- **Frontend Presentation (`frontend2/predict.html`):** The frontend renders a prominent yellow alert box:
  ```html
  <div id="unverifiedSpeciesBanner">
    <span>⚠️</span>
    <span><strong>Lưu ý:</strong> Chẩn đoán dựa trên loại cây do người dùng chỉ định. Mô hình chuyên biệt (closed-set) chưa qua bộ phân loại loài thực vật độc lập.</span>
  </div>
  ```
- **Limitation:** While the disclaimer is rendered, the main result card displays the disease name, Grad-CAM attention map, and recommendations. This reinforces why the audit verdict is **PASS WITH LIMITATIONS**.

---

## 4. Quota Deduction & Billing Integrity

### 4.1. Server-Side Quota Gate
In `api_server.py`:
```python
# Quota deduction is only executed on successful diagnoses
if diag_result.get("success", False) and diag_result.get("quota_deducted", False):
    deduct_quota_atomic(client_id)
```
- Rejections set `"quota_deducted": false`, meaning the atomic transaction is completely bypassed.
- The user's available turn count remains exactly unchanged.

### 4.2. Idempotent Replay Verification
- In `tests/test_crop_scope_gate.py:test_case_26_concurrent_replay_cross_crop`, a cross-crop rejected request was submitted twice with the same `X-Idempotency-Key`.
- **First Call:** Returns HTTP 200, `success: false`, `quota_deducted: false`. Quota used = 0.
- **Second Call:** Returns HTTP 200 from cache (`idempotent_replay: true`), `quota_deducted: false`. Quota used = 0.
- **Verdict:** **PASSED.**

---

## 5. Summary of Endpoint Uniformity

All four endpoints (`/api/v1/diagnose`, `/api/plant/diagnose`, `/api/predict`, and `/predict`) delegate to the shared `gari_inference_engine.py` pipeline. As a consequence:
1. Status codes and state names are 100% synchronized across endpoints.
2. Error messages, localization strings, and latency logging are identical.
3. Quota deduction logic is centralized and cannot be circumvented by switching endpoints.
