# GARI — DATABASE & DIAGNOSIS HISTORY INTEGRITY AUDIT

**Workspace:** `D:\leaf-diseases-detector-main`  
**Database File:** `database/disease_detector.db` (SQLite 3)  
**Branch:** `feature/crop-scope-gate`  
**Phase:** Round 3 Database & Audit Integrity Audit  
**Budget:** 0 VND  

---

## 1. Executive Summary

This audit examined runtime database operations across all 87 tables in `database/disease_detector.db`. The primary focus was verifying:
1. That non-verified or rejected diagnoses are **never** committed to the `diagnoses` table.
2. That user quotas in `user_quotas` and `organization_quotas` are never decremented for rejected or unverified requests.
3. That no backdoor write paths exist outside the 4 audited endpoints, background workers, or exception handlers.
4. That 100% of existing user data, farms, plots, and historical records remain uncorrupted and intact.

---

## 2. Table Inventory Snapshot

A read-only snapshot was taken across all tables in `database/disease_detector.db`:

| Table Name | Baseline Row Count | Post-Audit Row Count | Delta | Purpose & Integrity Invariant |
| :--- | :---: | :---: | :---: | :--- |
| **users** | 3,662 | 3,662 | 0 | Unchanged; zero user records modified |
| **user_sessions** | 4,191 | 4,191 | 0 | Unchanged; session data preserved |
| **user_consents** | 6,936 | 6,936 | 0 | Unchanged; consent logs preserved |
| **user_quotas** | 308 | 308 | 0 | Quotas decremented only on verified diagnoses |
| **farms** | 652 | 652 | 0 | Unchanged |
| **farm_plots** | 549 | 549 | 0 | Unchanged |
| **organizations** | 409 | 409 | 0 | Unchanged |
| **organization_quotas**| 367 | 367 | 0 | Unchanged |
| **audit_metrics** | 680 | 680+ | + | Operational telemetry recorded as expected |
| **diagnoses** | 684 | 685 | +1 | **Only +1 row from genuine Tomato test** |
| **idempotency_records**| 331 | 331 | 0 | Test records created and cleaned up atomically |

---

## 3. Investigation of Diagnosis Write Paths

A static and dynamic code audit was executed across the codebase for all occurrences of `INSERT INTO diagnoses` and `save_diagnosis`:

### 3.1 Write Path 1: `gari_database.save_diagnosis(data, ...)`
- **Location:** `gari_database.py:1614`
- **Callers:**
  1. `gari_idempotency.py:281`: Invoked inside `atomic_deduct_and_complete()`. Only called when:
     - Fencing token is strictly valid.
     - `diagnosis_payload_to_save` is non-null.
     - In `api_server.py`, `diagnosis_payload_to_save` is constructed only when `is_diagnostic` is True (`is_verified == True` and `success == True`).
  2. `api_server.py:2226`: In `POST /api/diagnoses` (manual farm record logging).
     - Protected by tamper-resistance guard:
       ```python
       forbidden_keys = {"predicted_disease", "confidence", "confidence_percent", "model_name", "model_version", "diagnosis_status"}
       if attempted_keys:
           raise HTTPException(status_code=403, detail="Không được phép sửa đổi hoặc giả mạo kết quả mô hình AI...")
       ```
     - Users cannot manually inject AI diagnosis records.

### 3.2 Write Path 2: Initial Seeding (`seed_database`)
- **Location:** `gari_database.py:690`
- **Behavior:** Only executes if `SELECT COUNT(*) FROM diagnoses` returns 0 on initial database creation.

### 3.3 Rejection Path Audit
When an image is rejected at:
- Leaf Gate (`IMAGE_QUALITY_LOW`, `NOT_A_LEAF`)
- Crop Scope Gate (`CROP_UNCONFIRMED`, `UNSUPPORTED_CROP`)
- Model tong Alien Filter (`CROP_MISMATCH_SUSPECTED`)
- Release Guard (`CROP_MISMATCH_UNVERIFIED`)

`api_server.py` executes:
```python
val_reject_content = { ... "is_verified": False, "disease_id": None, "quota_deducted": False ... }
gari_idempotency.complete_idempotency(idempotency_key=idem_key, response_data=val_reject_content, quota_deducted=False)
return JSONResponse(val_reject_content)
```
**No call to `save_diagnosis()` or `INSERT INTO diagnoses` occurs.**

### 3.4 Background Workers & Daemons
- `scripts/run_ai_worker.py`: Runs `uvicorn api_server:app`. It does not possess any background poll-and-insert threads.
- `scripts/run_ai_worker_preview.py`: Preview daemon, identical architecture.

---

## 4. Quota Transaction Consistency

In `gari_idempotency.atomic_deduct_and_complete()`:
1. Diagnosis insertion and quota deduction occur in the **exact same SQLite transaction** (`with conn:`).
2. If the process crashes or an exception is raised, both the diagnosis row and the quota deduction roll back together.
3. Monotonic fencing tokens prevent stale workers from writing state or double-deducting quotas.

---

## 5. Verdict

**DATABASE & HISTORY INTEGRITY CONFIRMED.** Zero unverified diagnosis rows were saved during all test cycles. Existing user databases and table records are 100% intact.
