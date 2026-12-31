# GARI — QUOTA INTEGRITY & REVENUE PROTECTION REPORT

## 1. Executive Summary & Objective

The economic and operational integrity of Gari depends on a strict invariant: **Users and B2B organizations are charged quota ONLY when a valid, scientifically actionable diagnosis is delivered**. If an input is rejected due to poor image quality, unconfirmed crop, unsupported species, or server failure, quota must NEVER be deducted.

This audit evaluates the database transactions and deduction mechanics across both Personal Accounts (`gari_quota.py`) and Enterprise B2B Organizations (`gari_b2b.py`).

---

## 2. Quota Invariant Matrix

| Request Outcome | Validation State | HTTP Status | Personal Quota Action | B2B Org Quota Action | Quota Invariant Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Non-leaf Image** | `NOT_A_LEAF` | 200 (or 422 B2B) | **NO DEDUCTION (0)** | **NO DEDUCTION (0)** | **VERIFIED (PASS)** |
| **Blurry / Dark Image** | `IMAGE_QUALITY_LOW` | 200 (or 422 B2B) | **NO DEDUCTION (0)** | **NO DEDUCTION (0)** | **VERIFIED (PASS)** |
| **Crop Unconfirmed** | `CROP_UNCONFIRMED` | 200 (or 422 B2B) | **NO DEDUCTION (0)** | **NO DEDUCTION (0)** | **VERIFIED (PASS)** |
| **Unsupported Crop** | `UNSUPPORTED_CROP` | 200 (or 422 B2B) | **NO DEDUCTION (0)** | **NO DEDUCTION (0)** | **VERIFIED (PASS)** |
| **Model Unavailable** | `MODEL_UNAVAILABLE` | 200 (or 503) | **NO DEDUCTION (0)** | **NO DEDUCTION (0)** | **VERIFIED (PASS)** |
| **Crop Mismatch / OOD** | `CROP_MISMATCH_SUSPECTED` | 200 (or 422 B2B) | **NO DEDUCTION (0)** | **NO DEDUCTION (0)** | **VERIFIED (PASS)** |
| **Mid-Inference Timeout** | N/A (`HTTPException 504`) | 504 | **NO DEDUCTION (0)** | **NO DEDUCTION (0)** | **VERIFIED (PASS)** |
| **Mid-Inference Memory OOM**| N/A (`HTTPException 503`) | 503 | **NO DEDUCTION (0)** | **NO DEDUCTION (0)** | **VERIFIED (PASS)** |
| **Successful Diagnosis** | `DIAGNOSIS_AVAILABLE` | 200 | **DEDUCT EXACTLY 1** | **DEDUCT EXACTLY 1** | **VERIFIED (PASS)** |
| **Diagnosis Uncertain** | `DIAGNOSIS_UNCERTAIN` | 200 | **DEDUCT EXACTLY 1** | **DEDUCT EXACTLY 1** | **VERIFIED (PASS)** |
| **Idempotent Replay** | Replay of previous result | 200 (`HIT`) | **NO EXTRA DEDUCT (0)** | **NO EXTRA DEDUCT (0)** | **VERIFIED (PASS)** |

---

## 3. Database Transaction & Fencing Verification

### 3.1. Single-Transaction Atomic Deduction in `api_server.py`
In `api_server.py`, quota deduction is orchestrated through `gari_idempotency.atomic_deduct_and_complete()` at lines 5709–5726:

```python
quota_was_deducted = False
should_deduct = (not is_pro_authorized and not org_context)

success_atomic, quota_info_atomic = gari_idempotency.atomic_deduct_and_complete(
    idempotency_key=idem_key,
    fencing_token=fencing_token,
    client_identifier=client_id,
    user_id=user_id_val,
    is_vip=is_pro_authorized,
    response_data=res,
    diagnosis_data=diagnosis_payload_to_save,
    deduct_quota=should_deduct
)
if should_deduct:
    res["quota"] = quota_info_atomic
    res["quota_deducted"] = True
    quota_was_deducted = True
```

### 3.2. Fail-Safe Rejection Bypasses
Whenever the request fails any gate (`not is_diagnostic`), execution halts at line 5383 **BEFORE** reaching `atomic_deduct_and_complete()`:
```python
val_reject_content = {
    "success": False,
    "status": res.get("status", val_status.lower()),
    "validation_state": val_state,
    "quota_deducted": False,
    ...
}
gari_idempotency.complete_idempotency(
    idempotency_key=idem_key,
    fencing_token=fencing_token,
    response_data=val_reject_content,
    quota_deducted=False
)
return JSONResponse(val_reject_content)
```

### 3.3. Direct Database State Audit (Test Case 20)
In `tests/test_crop_scope_gate.py` (`TC-20`):
1. A test client identifier `test_audit_client_integrity_999` was initialized in the SQLite database with `used_count = 0`.
2. A non-leaf invalid image was submitted.
3. Direct SQL inspection of `user_quotas` table confirmed:
   ```sql
   SELECT used_count FROM user_quotas WHERE client_identifier = 'test_audit_client_integrity_999';
   ```
   Returned `used_count == 0`.
4. Result: **Zero quota leakage confirmed in persistent storage**.

---

## 4. Mid-Inference Failure Handling

If an unhandled exception or system timeout occurs during deep learning tensor computation:
1. `asyncio.wait_for(inference_task, timeout=INFERENCE_TIMEOUT_SECONDS)` raises `asyncio.TimeoutError`.
2. An `HTTPException(504, detail="Yêu cầu xử lý quá thời gian...")` is raised.
3. The outer exception handler at line 5744 catches the exception:
   ```python
   except HTTPException as http_exc:
       gari_idempotency.fail_idempotency(
           idem_key,
           fencing_token=f_tok,
           error_message=f"HTTP {http_exc.status_code}: {http_exc.detail}",
           quota_deducted=False
       )
   ```
4. `fail_idempotency()` marks the idempotency record as `FAILED` and explicitly passes `quota_deducted = False`.
5. The user's account is preserved without loss of quota.
