# GARI FRONTEND STATE REGRESSION & UI SAFETY AUDIT

**Project:** Gari — AI Plant Disease Diagnosis  
**Target File:** `frontend2/predict.html`  
**Workspace:** `D:\leaf-diseases-detector-main`  
**Branch:** `feature/crop-scope-gate`  
**Date:** 2026-11-22  
**Audit Scope:** Client-side state transitions, result card rendering, treatment masking, and stale data prevention  
**Audit Status:** **PASS**  

---

## 1. Executive Summary

An audit of `frontend2/predict.html` was conducted to verify that client-side UI rendering strictly honors backend safety contracts. The frontend was audited against unverified crop states (`CROP_MISMATCH_UNVERIFIED`, `CROP_MISMATCH_SUSPECTED`), optical rejections (`NOT_A_LEAF`, `IMAGE_QUALITY_LOW`), unsupported crops (`UNSUPPORTED_CROP`), and timeout/network error states.

### Core UI Safety Mandates:
1. **Unverified states MUST NOT render the confirmed disease card (`activeResultCard`).**
2. **Unverified states MUST NOT render chemical/biological treatments or prescriptions.**
3. **Stale results from previous inferences MUST NOT linger during retries or failures.**
4. **The UI MUST explicitly explain to the farmer why the result is unavailable.**
5. **The UI MUST display zero quota deduction notices.**

---

## 2. Frontend State Machine Verification

The frontend implements a centralized response renderer `renderPipelineResponse(data)` and state transition manager `setDiagnosisState(status, message)`.

```
[ Upload / Diagnose Click ]
            │
            ▼
     hideAllResults()  ───> Hides: activeResultCard, infoNoticeCard, rejectionCard, etc.
            │
            ▼
  [ Fetch /api/plant/diagnose ]
            │
    ┌───────┴────────────────────────┬─────────────────────────┐
    ▼                                ▼                         ▼
[ Leaf Quality Gate Fail ]  [ Crop Scope / Unverified ]  [ Verified Diagnosis ]
    │                                │                         │
    ▼                                ▼                         ▼
leafValidationFailureCard       infoNoticeCard            activeResultCard
(NOT_A_LEAF / LOW_QUALITY)   (CROP_MISMATCH_UNVERIFIED/    (Only if is_verified
- Quota: Kept                CROP_MISMATCH_SUSPECTED)       === true)
- Treatment: Hidden          - Quota: Kept                 - Quota: Deducted
                             - Treatment: Hidden           - Treatment: Shown
```

---

## 3. Detailed UI Component Audit

### 3.1 Protection Against Stale Data Leakage (`hideAllResults`)
- **Location:** `frontend2/predict.html` (lines 3938–3953)
- **Implementation:**
  ```javascript
  function hideAllResults() {
      const ids = [
          'emptyStateResult',
          'leafValidationFailureCard',
          'infoNoticeCard',
          'cropConfirmationCard',
          'rejectionCard',
          'uncertainCard',
          'activeResultCard',
          'progressPipeline'
      ];
      for (const id of ids) {
          const el = document.getElementById(id);
          if (el) el.style.display = 'none';
      }
  }
  ```
- **Audit Finding:** `hideAllResults()` is executed at the very beginning of `renderPipelineResponse(data)`. Therefore, if a user previously diagnosed a healthy tomato leaf and subsequently uploads an unverified coffee leaf, `activeResultCard` is immediately hidden. Stale data cannot bleed into unverified states.

### 3.2 Interception of Unverified and Suspected Mismatches (Branch 0B)
- **Location:** `frontend2/predict.html` (lines 4286–4328)
- **Implementation:**
  ```javascript
  // 0B. CROP MISMATCH SUSPECTED OR UNVERIFIED (RELEASE GUARD)
  if (data.status === 'crop_mismatch_suspected' || data.validation_state === 'CROP_MISMATCH_SUSPECTED' ||
      data.status === 'crop_mismatch_unverified' || data.validation_state === 'CROP_MISMATCH_UNVERIFIED') {
      const card = document.getElementById('infoNoticeCard');
      if (card) {
          card.style.display = 'block';
          const isSuspected = (data.status === 'crop_mismatch_suspected' || data.validation_state === 'CROP_MISMATCH_SUSPECTED');
          const pill = document.getElementById('infoNoticePill');
          if (pill) {
              pill.textContent = isSuspected ? 'NGHI VẤN SAI LOÀI CÂY TRỒNG' : 'CHƯA XÁC MINH ĐƯỢC LOÀI CÂY';
              pill.className = isSuspected ? 'pill pill-danger' : 'pill pill-warning';
          }
          const title = document.getElementById('infoNoticeTitle');
          if (title) {
              title.textContent = isSuspected ? 'Nghi vấn ảnh không khớp với loài cây đã chọn' : 'Chưa đủ căn cứ xác minh loài cây trong ảnh';
          }
          const quotaMsg = data.quota_notice || 'Lượt phân loại của bạn được giữ nguyên (không bị trừ).';
          const msg = document.getElementById('infoNoticeMessage');
          if (msg) {
              msg.textContent = (data.message || data.reason || 'Hệ thống chưa đủ cơ sở xác nhận ảnh lá cây khớp với loài cây đã chỉ định.') + ' ' + quotaMsg;
          }
          ...
      }
      toast(data.message || 'Chưa đủ căn cứ xác minh loài cây trong ảnh.');
      return; // CRITICAL: Exits before activeResultCard is rendered!
  }
  ```
- **Audit Finding:** The explicit `return;` statement halts execution before reaching lines 4340+, where `activeResultCard`, disease badges, probability meters, and treatment cards are populated.
- **Treatment Suppression:** Guaranteed. The treatment card element remains hidden (`display: none`).

### 3.3 Clear Farmer Communication & Zero Quota Notice
- **Badge / Pill:** Clearly labeled `'NGHI VẤN SAI LOÀI CÂY TRỒNG'` (red pill) or `'CHƯA XÁC MINH ĐƯỢC LOÀI CÂY'` (amber warning pill).
- **Explanation:** Informs the farmer that species-level identification requires clearer venation or specialist validation.
- **Quota Guarantee:** Renders `"Lượt phân loại của bạn được giữ nguyên (không bị trừ)."` directly inside `infoNoticeMessage`.

### 3.4 Error, Cancellation, and Timeout Resilience
- **Abort / Cancel:** `btnCancelDiagnosis` calls `diagnosisRequest.controller.abort()`, invokes `clearStageTimers()`, sets state to `'cancelled'`, and calls `hideAllResults()`.
- **Gateway Timeout (504):** Displays retry toast with message: *"Quá thời gian phản hồi từ máy chủ AI (Timeout). Bạn có thể nhấn Thử lại an toàn."* Zero quota deducted.
- **Queue Saturation (503):** Informs farmer that AI queue is full and prompts them to wait a few seconds without deducting quota.

---

## 4. Conclusion

`frontend2/predict.html` satisfies all UI safety requirements:
- Confirmed disease cards cannot be rendered on unverified crops.
- Treatment and pesticide recommendations cannot be exposed.
- Stale previous results are wiped on every attempt.
- Farmers receive transparent notices and quota protection.
