# GARI QUOTA AND DIAGNOSIS HISTORY INTEGRITY AUDIT

**Project:** Gari — AI Plant Disease Diagnosis  
**Branch:** `feature/crop-scope-gate`  
**Workspace:** `D:\leaf-diseases-detector-main`  
**Date:** 2026-11-22  
**Test Scripts:** `scratch/test_quota_concurrency.py` & `scratch/audit_api_contracts_and_bypass.py`  
**Database Tested:** Isolated local SQLite (`database/_test_audit_concurrency.db` and local `database/disease_detector.db`)  
**Audit Status:** **100% PASS — ZERO INTEGRITY LEAKAGE**  

---

## 1. Executive Summary

An audit of quota accounting and diagnosis history persistence was conducted to ensure financial and data integrity. Under no circumstances should an unverified diagnosis, an alien crop, a system error, or a duplicate network replay deduct a user's quota or save a false disease record into the permanent history table.

### Core Integrity Guarantees Verified:
1. **Single-Transaction Atomicity:** Quota deduction, history logging, and idempotency status completion succeed or fail together within a single SQLite transaction.
2. **Zero Quota on Rejection / Unverified:** In all rejected or unverified paths, quota deduction is completely skipped (`quota_deducted: False`).
3. **Zero History Poisoning:** Only verified diagnoses (`is_verified: True`) are stored in `diagnoses` as actionable records.
4. **RFC 9110 Idempotency Compliance:** Duplicate keys with identical payloads return cached responses with zero incremental quota deduction; reused keys with conflicting payloads are rejected with HTTP 422.

---

## 2. Test Execution Matrix (7 Concurrency & Integrity Tests)

Tests executed via `scratch/test_quota_concurrency.py`:

| Test ID | Test Scenario | Mechanism Under Test | Expected Behavior | Actual Behavior | Result |
| :---: | :--- | :--- | :--- | :--- | :---: |
| **Q-01** | Initial Request Claim | `begin_or_get_idempotency` | State: `NEW`, token=1 | State: `NEW`, token=1 | **PASS** |
| **Q-02** | In-flight Concurrent Request | Idempotency lock / claim | Intercept as `IN_PROGRESS` | State: `IN_PROGRESS` | **PASS** |
| **Q-03** | Reused Key with Changed Payload | RFC 9110 Hash Validation | Reject as `PAYLOAD_MISMATCH` | HTTP 422 `PAYLOAD_MISMATCH` | **PASS** |
| **Q-04** | Atomic Deduction & Completion | `atomic_deduct_and_complete`| Deduct quota from 5 to 4, save record | Quota: used=1, remain=4 | **PASS** |
| **Q-05** | Replay of Completed Request | Idempotency cache hit | Return cached, quota unchanged | `idempotent_replay: true`, quota=4 | **PASS** |
| **Q-06** | Mid-Inference Failure / Timeout| `fail_idempotency` | Mark `FAILED`, quota not deducted | State: `FAILED`, quota refund=0 | **PASS** |
| **Q-07** | Fencing Token Conflict | `StaleOwnershipError` | Stale worker aborted atomically | Transaction rolled back | **PASS** |

---

## 3. High-Concurrency & Stress Integrity Results

Executed via `scratch/audit_api_contracts_and_bypass.py`:

### 3.1 5 Concurrent Unverified Requests Test
- **Payload:** 5 concurrent HTTP POST requests to `/api/plant/diagnose` for crop `"coffee"`.
- **System Behavior:**
  - Admitted requests: Safely processed through Leaf Gate and Crop Scope Gate, returning HTTP 200 with `quota_deducted: False` and `is_verified: False`.
  - Queued requests: Managed via `INFERENCE_SEMAPHORE` (1 active) and bounded queue (`MAX_INFERENCE_QUEUE_DEPTH = 3`).
  - Queue-saturated requests: Rejected safely with HTTP 503 (`"Hàng đợi chẩn đoán AI đã đạt giới hạn tối đa"`), with zero quota deduction.
- **Quota Impact:** **Exactly 0 quota deducted across all concurrent requests**.

### 3.2 Database History Poisoning Verification
- **Table Checked:** `diagnoses` in `database/disease_detector.db`.
- **Pre-Audit Baseline:** 75 existing rows (from legacy tests).
- **Post-Audit Final Count:** 75 rows.
- **Delta:** **0 new rows**.
- **Conclusion:** Zero unverified coffee, black pepper, or rice requests were committed to the permanent diagnoses history table.

---

## 4. Quota Security Architecture Summary

```
                      [ Incoming Request ]
                               │
                               ▼
                   [ Check Quota Pre-flight ]
                    (can_proceed? if no -> 429)
                               │
                               ▼
                    [ Crop Scope Gate ]
           (is_verified === true && success === true?)
                   /                         \
                YES                           NO
                 │                             │
                 ▼                             ▼
   [ atomic_deduct_and_complete ]     [ complete_idempotency ]
   - Quota Deducted: TRUE             - Quota Deducted: FALSE
   - History Saved: YES               - History Saved: NO
   - Status: DIAGNOSIS_AVAILABLE      - Status: CROP_MISMATCH_UNVERIFIED
                                      - Treatment: Suppressed
```

---

## 5. Conclusion

The quota accounting and history logging mechanisms are robust, atomic, and crash-resilient:
- Unverified requests cannot deduct quota.
- Failed or timed-out requests cannot deduct quota.
- Unverified requests cannot write confirmed diagnoses to historical records.
