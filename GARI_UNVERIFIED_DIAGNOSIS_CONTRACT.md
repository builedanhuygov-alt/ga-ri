# GARI UNVERIFIED DIAGNOSIS CONTRACT & API SPECIFICATION

**Project:** Gari — AI Plant Disease Diagnosis  
**Branch:** `feature/crop-scope-gate`  
**Workspace:** `D:\leaf-diseases-detector-main`  
**Status:** ENFORCED & AUDITED  
**Date:** 2026-11-22  

---

## 1. Executive Summary & Core Invariant

During the Release Guard Final Safety Audit (`GARI_RELEASE_GUARD_FINAL_AUDIT.md`), a critical security and diagnostic integrity vulnerability was identified:
- The system allowed `is_verified: false` to coexist with `state: "DIAGNOSIS_AVAILABLE"`, exposing specialist disease classifications, treatment recommendations, and deducting user diagnosis quotas for crops whose species could not be independently verified.

### Absolute System Invariant
$$\mathbf{Invariant:}\quad (\mathtt{is\_verified} = \mathbf{False}) \implies (\mathtt{disease\_id} = \mathbf{null}) \land (\mathtt{quota\_deducted} = \mathbf{false}) \land (\mathtt{recommendations} = []) \land (\mathtt{state} \ne \text{"DIAGNOSIS\_AVAILABLE"})$$

**Under no condition** shall the Gari backend or API surface provide actionable disease names, chemical/biological treatments, or deduct customer quota if the crop species in the uploaded leaf image has not been positively verified by an evaluated classifier.

---

## 2. API Contract Specification

This contract applies uniformly across all public diagnosis endpoints:
- `POST /api/plant/diagnose`
- `POST /api/predict`
- `POST /predict`
- `POST /api/v1/diagnose` (when authenticated)

### 2.1 State Matrix

| Crop Type | Species Verification Capability | `is_verified` | `crop_verification_status` | `disease_id` | `recommendations` | `quota_deducted` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Tomato** | Positive Model tong Classifier | `true` | `VERIFIED` | `string` | `list[str]` | `true` |
| **Maize (Corn)** | Positive Model tong Classifier | `true` | `VERIFIED` | `string` | `list[str]` | `true` |
| **Bell Pepper** | Logit Masked Model tong | `true` | `VERIFIED` | `string` | `list[str]` | `true` |
| **Alien PlantVillage** | Negative Model tong Alien Filter | `false` | `CROP_MISMATCH_SUSPECTED` | `null` | `[]` | `false` |
| **Coffee** | Unverified Species (No Evaluated Classifier) | `false` | `CROP_MISMATCH_UNVERIFIED` | `null` | `[]` | `false` |
| **Black Pepper** | Unverified Species (No Evaluated Classifier) | `false` | `CROP_MISMATCH_UNVERIFIED` | `null` | `[]` | `false` |
| **Rice** | Unverified Species (Morphology Only) | `false` | `CROP_MISMATCH_UNVERIFIED` | `null` | `[]` | `false` |
| **Durian / Chili** | Placeholder / Unsupported | `false` | `CROP_UNSUPPORTED` / `UNVERIFIED`| `null` | `[]` | `false` |

---

## 3. Wire Format Schema (JSON)

### 3.1 Unverified Crop Response (`CROP_MISMATCH_UNVERIFIED`)

When a user submits an image for an unverified specialist crop (e.g. Coffee, Black Pepper, Rice without a species-level classifier):

```json
{
  "success": false,
  "status": "CROP_MISMATCH_UNVERIFIED",
  "crop_verification_status": "CROP_MISMATCH_UNVERIFIED",
  "is_verified": false,
  "confidence": 0.0,
  "disease_id": null,
  "disease_name": null,
  "disease_name_vi": null,
  "crop": "coffee",
  "crop_name_vi": "Cà phê",
  "recommendations": [],
  "symptoms": [],
  "causes": [],
  "quota_deducted": false,
  "quota_remaining": 5,
  "message": "Không thể xác minh độc lập loài cây 'coffee' trong ảnh. Để đảm bảo an toàn nông nghiệp, chẩn đoán bệnh chưa được kích hoạt.",
  "risk_mitigation": {
    "action_required": "Vui lòng chụp lại cận cảnh một phiến lá cà phê rõ nét hoặc tham khảo ý kiến chuyên gia bảo vệ thực vật.",
    "treatment_suppressed": true,
    "quota_refunded": true
  }
}
```

### 3.2 Alien Crop Suspected Response (`CROP_MISMATCH_SUSPECTED`)

When an uploaded image is identified as belonging to an alien crop family (e.g., Potato leaf submitted as Coffee, or Bell Pepper submitted as Black Pepper):

```json
{
  "success": false,
  "status": "CROP_MISMATCH_SUSPECTED",
  "crop_verification_status": "CROP_MISMATCH_SUSPECTED",
  "is_verified": false,
  "confidence": 0.0,
  "disease_id": null,
  "disease_name": null,
  "disease_name_vi": null,
  "crop": "coffee",
  "crop_name_vi": "Cà phê",
  "recommendations": [],
  "symptoms": [],
  "causes": [],
  "quota_deducted": false,
  "message": "Nghi vấn ảnh là lá Khoai tây (98.4%), không khớp với cây Cà phê đã chọn.",
  "alien_detection": {
    "detected_crop": "Potato",
    "detected_prob": 0.9837,
    "confidence_threshold": 0.50
  }
}
```

---

## 4. Frontend Rendering Rules & UI Safety

The Gari web frontend client (`web/` or API consumer) must adhere to the following display invariants:

1. **Diagnosis Card Suppression**:
   - IF `is_verified === false` OR `crop_verification_status !== "VERIFIED"`, the UI **MUST NOT** render the Diagnosis Results Card.
   - The disease severity badge, disease name title, and probability bar must remain hidden.

2. **Treatment & Prescription Masking**:
   - Treatment recommendations, chemical sprays, organic remedies, and agricultural procedures **MUST NOT** be rendered if `is_verified === false`.
   - Rationale: Recommending copper fungicide or pesticide for an unverified crop species can cause phytotoxicity, crop death, or economic ruin for farmers.

3. **Quota Alert Banner**:
   - The UI displays an informative zero-cost banner:
     > *"Chẩn đoán được tạm dừng do chưa thể xác minh loài cây. Lượt dùng của bạn không bị trừ."*
   - Quota counter remains unchanged.

4. **Species Guidance Modal**:
   - Guidance on capturing clear single-leaf images with appropriate lighting, uncluttered background, and distinct venation.

---

## 5. Verification & Test Evidence

The contract was validated across all 3 diagnosis endpoints via automated tests in `tests/test_crop_scope_gate.py`:

```
test_case_31_is_verified_false_contract .................... PASS
test_case_32_no_recommendations_on_unverified .............. PASS
test_case_33_zero_quota_on_unverified_endpoints ............ PASS
test_case_34_all_diagnosis_endpoints_contract .............. PASS
test_case_35_frontend_unverified_rendering_contract ........ PASS
```

- **Quota Guarantee**: Confirmed `quota_deducted == false` across 100% of unverified requests.
- **Payload Guarantee**: Confirmed `disease_id == None` and `recommendations == []` across all endpoints.
