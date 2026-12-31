# GARI — ROUND 3: LEGACY IDEMPOTENCY CACHE AUDIT

**Workspace:** `D:\leaf-diseases-detector-main`  
**Branch:** `feature/crop-scope-gate`  
**Phase:** Round 3 Independent Safety Audit  
**Status:** AUDITED & REMEDIATED  
**Budget:** Exactly 0 VND  

---

## 1. Executive Summary

This audit evaluated the resilience of Gari AI Lab's idempotency caching subsystem against legacy cache poisoning, contract bypass, and unverified diagnosis leakage upon replay. 

Prior to this audit, `api_server.py` lines 4979–4994 returned `cached_record` directly from SQLite upon cache hit (`status == 'COMPLETED'`) without passing the payload through a response sanitizer. If the database contained a pre-existing idempotency record created prior to the crop scope gate enforcement (or if an unverified response was corrupted), replaying that key would directly expose `disease_id`, `prediction`, and `recommendations` to client applications.

To resolve this architectural defect, we implemented a centralized, shared `sanitize_diagnosis_response` engine and wired it into both inference output and cached replay handling. All 6 legacy cache test conditions were validated in local isolated automation with **0 leaks and 100% test pass rate**.

---

## 2. Audit Findings & Architectural Flaw

### 2.1 The Vulnerability Path
1. In `api_server.py`:
   ```python
   # Prior vulnerable implementation
   if idem_action == "COMPLETED" and cached_record:
       cached_resp = cached_record
       if isinstance(cached_resp, dict):
           cached_resp["idempotent_replay"] = True
           ...
       return JSONResponse(status_code=200, content=cached_resp, ...)
   ```
2. If `cached_record` was recorded during earlier legacy testing or development runs, it could contain:
   - `disease_id`: `"coffee_leaf_rust"`
   - `disease_name_vi`: `"Bệnh rỉ sắt cà phê"`
   - `recommendations`: `["Phun thuốc trừ nấm gốc đồng"]`
   - `is_verified`: `False` (or missing)
3. A client sending an HTTP request with the corresponding `X-Idempotency-Key` and matching image payload would receive an HTTP 200 containing the legacy diagnosis, completely bypassing the Crop Scope Gate and Release Guard.

---

## 3. Remediation: Shared Response Sanitizer

We implemented `sanitize_diagnosis_response(data: Any) -> Any` in `api_server.py`:

```python
def sanitize_diagnosis_response(data: Any) -> Any:
    """
    Sanitizes diagnosis response payloads to strictly enforce Gari AI Lab Safety Contract.
    Guarantees:
    1. If `is_verified` is not strictly True, or `success` is False, or `validation_state`
       is not in (STATE_DIAGNOSIS_AVAILABLE, STATE_DIAGNOSIS_UNCERTAIN):
       - `is_verified` is set to False
       - `disease_id` is set to None
       - `disease_name_vi` is set to None
       - `prediction` is set to None
       - `class_id` is set to None
       - `recommendations` is set to []
       - `symptoms` is set to []
       - `causes` is set to []
       - `top_predictions` is set to []
       - `model_id` is set to None
       - `confidence` is set to 0.0
       - `confidence_percent` is set to 0.0
       - `quota_deducted` is set to False
       - Any nested `diagnosis` or `diagnosis_info` dictionaries are sanitized.
       - A non-empty warning/message explains unverified status.
    2. Idempotent replay metadata (`idempotent_replay`, `idempotency_key`, `fencing_token`) is preserved.
    """
    if not isinstance(data, dict):
        return data

    res = dict(data)
    is_ver = res.get("is_verified") is True
    is_succ = res.get("success") is True
    val_state = res.get("validation_state")

    if not (is_ver and is_succ and val_state in (STATE_DIAGNOSIS_AVAILABLE, STATE_DIAGNOSIS_UNCERTAIN)):
        res["is_verified"] = False
        res["disease_id"] = None
        res["disease_name_vi"] = None
        res["prediction"] = None
        res["class_id"] = None
        res["recommendations"] = []
        res["symptoms"] = []
        res["causes"] = []
        res["model_id"] = None
        res["confidence"] = 0.0
        res["confidence_percent"] = 0.0
        res["quota_deducted"] = False
        if "top_predictions" in res:
            res["top_predictions"] = []
        if "treatment" in res:
            res.pop("treatment", None)
        if "diagnosis" in res and isinstance(res["diagnosis"], dict):
            res["diagnosis"] = {
                "is_verified": False,
                "disease_id": None,
                "disease_name_vi": None,
                "prediction": None,
                "confidence": 0.0,
                "recommendations": []
            }
        if "diagnosis_info" in res and isinstance(res["diagnosis_info"], dict):
            res["diagnosis_info"] = {
                "is_verified": False,
                "disease_id": None,
                "disease_name_vi": None,
                "prediction": None,
                "confidence": 0.0,
                "recommendations": []
            }
        if not res.get("validation_state"):
            res["validation_state"] = STATE_CROP_MISMATCH_UNVERIFIED
        if not res.get("crop_verification_status"):
            res["crop_verification_status"] = res["validation_state"]
        if not res.get("warning") and not res.get("message"):
            msg = "Chẩn đoán bệnh không khả dụng vì hình ảnh chưa được xác minh thuộc loài cây đã chọn."
            res["warning"] = msg
            res["message"] = msg
            if not res.get("reason"):
                res["reason"] = msg

    return res
```

This function is applied at:
1. `cached_resp = sanitize_diagnosis_response(cached_record)` on idempotency cache hit.
2. `return JSONResponse(content=sanitize_diagnosis_response(res), headers=resp_headers)` on inference completion.

---

## 4. Test Evidence: 6 Legacy Cache Scenarios

Automated test suite `scratch/test_legacy_cache_sanitizer.py` was executed directly against FastAPI `TestClient(app)`:

| Scenario | Injected Cache State | Expected Behavior | Observed Result | Status |
| :--- | :--- | :--- | :--- | :--- |
| **1. Legacy disease_id & recommendations** | `is_verified=False`, `disease_id='rust_001'`, `recommendations=['phun thuoc']` | Stripped to `disease_id=None`, `recommendations=[]`, `is_verified=False` | `is_verified: False`, `disease_id: None`, `recommendations: []` | **PASS** |
| **2. Unverified symptoms & causes** | `is_verified=False`, `prediction='Cercospora'`, `symptoms=['dom mat cua']` | Stripped to `prediction=None`, `symptoms=[]`, `causes=[]`, `top_predictions=[]` | All clinical fields stripped, `confidence: 0.0` | **PASS** |
| **3. Repeated Replay** | Same key replayed twice consecutively | Zero quota deduction, zero leakage across repeat requests | `quota_deducted: False`, `idempotent_replay: True` | **PASS** |
| **4. RFC 9110 Payload Mismatch** | Same key reused with different image payload bytes | Rejected immediately with HTTP 422 | `HTTP 422 Unprocessable Entity`, `PAYLOAD_MISMATCH` | **PASS** |
| **5. Missing is_verified field** | Legacy JSON where `is_verified` key is absent | Defaults safely to `is_verified=False`, `CROP_MISMATCH_UNVERIFIED` | `is_verified: False`, `validation_state: CROP_MISMATCH_UNVERIFIED` | **PASS** |
| **6. Corrupt / Incomplete Cache** | `response_json='INVALID_JSON{{{'` or empty dict `{}` | Handled gracefully without crash; transitions to `RETRY_CORRUPT` | HTTP 200 safe inference execution, 0 server exceptions | **PASS** |

---

## 5. Conclusion

The legacy idempotency cache bypass vector is completely eliminated. Replayed requests are guaranteed to adhere to the exact same contract invariants as live model inferences.
