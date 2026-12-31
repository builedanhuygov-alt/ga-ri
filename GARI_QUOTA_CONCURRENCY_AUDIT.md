# GARI — QUOTA INTEGRITY & CONCURRENCY AUDIT REPORT

**Project:** Gari AI Plant Disease Diagnosis  
**Workspace:** `D:\leaf-diseases-detector-main`  
**Test Suite:** `scratch/test_quota_concurrency.py`  
**Branch:** `feature/crop-scope-gate`  
**Storage Architecture:** Local WAL-Mode SQLite vs Neon Production Boundary  
**Date:** 2026-11-21  

---

## 1. Executive Summary

A critical requirement of Gari's diagnostic service is **zero-leakage quota integrity**. In mobile agricultural deployments, farmers frequently operate under unstable cellular connectivity (3G/4G with packet drops), leading to rapid UI double-taps, automatic HTTP client retries, timeouts, and network drops mid-inference.

This audit validates that Gari's idempotency and quota subsystems guarantee:
1. **No double deduction** on rapid duplicate clicks or retries.
2. **Zero quota loss** if an inference job fails, times out, or crashes midway.
3. **Atomic commit** of diagnosis records and quota decrements within a single ACID transaction.
4. **Strict isolation** of local test/staging databases from the remote Neon production database.

All 7 automated tests in the concurrency audit suite (`scratch/test_quota_concurrency.py`) passed with 100% success.

---

## 2. Concurrency Architecture & State Machine

Gari implements an atomic state machine governed by monotonic fencing tokens in SQLite:

```mermaid
stateDiagram-v2
    [*] --> NEW: Incoming Request with Idempotency Key
    NEW --> PROCESSING: Atomic INSERT/UPDATE (fencing_token = 1)
    
    PROCESSING --> IN_PROGRESS: Concurrent duplicate arrival (Blocked)
    PROCESSING --> PAYLOAD_MISMATCH: Same key, different hash (RFC 9110 409 Conflict)
    
    PROCESSING --> COMPLETED: Inference succeeds -> Atomic Quota Deduct + Save Diagnosis
    PROCESSING --> FAILED: Inference fails / times out -> Mark FAILED (quota_deducted=0)
    
    COMPLETED --> COMPLETED: Replay identical request -> Return cached response (0 quota)
    FAILED --> PROCESSING: Retry after failure -> Increment fencing_token (takeover)
    
    PROCESSING --> RETRY_STALE: Worker crash / timeout (>30s) -> New worker takeover (fencing_token + 1)
```

---

## 3. Empirical Test Results (`test_quota_concurrency.py`)

| Test ID | Scenario Description | Mechanism Under Test | Expected Behavior | Observed Result | Status |
| :---: | :--- | :--- | :--- | :--- | :---: |
| **TC-Q1** | **First Request Arrival** | `begin_or_get_idempotency()` | Claims `PROCESSING` state with `fencing_token=1`, action `NEW`. | `action=NEW`, `token=1` | <span style="color:green">**PASS**</span> |
| **TC-Q2** | **In-Flight Concurrent Duplicate** | Rapid double-click while worker 1 is running | Intercepted immediately with `IN_PROGRESS`. Does not trigger second inference. | `action=IN_PROGRESS`, second worker halted | <span style="color:green">**PASS**</span> |
| **TC-Q3** | **Payload Mismatch (RFC 9110)** | Client reuses idempotency key for completely different image | Rejects reuse with `PAYLOAD_MISMATCH` (HTTP 409 Conflict). | `action=PAYLOAD_MISMATCH` | <span style="color:green">**PASS**</span> |
| **TC-Q4** | **Single-Transaction Atomic Deduction** | `atomic_deduct_and_complete()` | Saves diagnosis row, deducts quota, marks `COMPLETED` in a single SQLite transaction. | `used_count: 0 -> 1`, `remaining: 5 -> 4` | <span style="color:green">**PASS**</span> |
| **TC-Q5** | **Cache Replay Without Quota Loss** | Identical request re-sent after completion | Returns cached diagnosis payload. Quota is **NOT** decremented again. | `action=COMPLETED`, `used_count` remains 1 | <span style="color:green">**PASS**</span> |
| **TC-Q6** | **Mid-Inference Failure / Timeout** | Simulated HTTP 504 / Gateway Timeout | Records `status=FAILED`, `quota_deducted=False`. Quota count untouched. | `status=FAILED`, `used_count` remains 1 | <span style="color:green">**PASS**</span> |
| **TC-Q7** | **Stale Worker Fencing Rollback** | Stale worker attempts write with superseded token | Fencing token mismatch raises `StaleOwnershipError`. Entire transaction rolls back. | Transaction aborted atomically | <span style="color:green">**PASS**</span> |

---

## 4. Deep-Dive: Failure Mode & Edge Case Analysis

### 4.1 In-Flight Duplicate Requests (Double-Clicks)
- **Problem:** A farmer taps "Chẩn đoán ngay" twice within 300 ms because the network indicator is slow.
- **Vulnerability if Unprotected:** Two inference threads run concurrently, burning 2 compute passes and deducting 2 quota points for the exact same photo.
- **Gari Protection:** 
  1. The API gateway generates `request_hash = SHA256(image_bytes + crop_id)`.
  2. The first request issues:
     ```sql
     INSERT INTO idempotency_records (idempotency_key, client_identifier, request_hash, status, fencing_token)
     VALUES (?, ?, ?, 'PROCESSING', 1);
     ```
  3. The second request hits a SQLite UNIQUE constraint or finds `status == 'PROCESSING'`. It immediately halts and returns `IN_PROGRESS` (HTTP 409 or polling status). No secondary inference is spawned.

### 4.2 Mid-Inference Failure, Timeout, or Process Crash
- **Problem:** During heavy ViT or ConvNeXt forward pass, the operating system kills the process (OOM), or the client connection drops with an HTTP 504 timeout.
- **Vulnerability if Unprotected:** The system deducted quota before inference began, permanently penalizing the user for a failed request.
- **Gari Protection:**
  1. Gari enforces **Inference-First, Atomic-Deduct-Last**. Quota is **never** deducted before inference succeeds.
  2. If inference crashes or raises an exception:
     ```python
     fail_idempotency(idempotency_key, fencing_token, error_message="HTTP 504: Timeout", quota_deducted=False)
     ```
  3. The user's `used_count` remains completely unchanged.
  4. If a worker completely crashes without writing `FAILED`, the record remains `PROCESSING`. When the client retries after 30 seconds, `stale_threshold_seconds` triggers: a new worker increments `fencing_token` to 2 and takes over. If the dead worker resurrects, its token (1) is stale and all its database writes are rejected.

### 4.3 Database Rollback on Error
- **Problem:** Quota deduction succeeds, but writing the diagnosis record to the database fails (e.g. disk full, schema constraint violation).
- **Gari Protection:** Both updates are bound within the same SQLite transaction block:
  ```python
  with conn: # Begins BEGIN IMMEDIATE
      save_diagnosis(...)
      UPDATE user_quotas SET used_count = used_count + 1 WHERE ...
      UPDATE idempotency_records SET status = 'COMPLETED' ...
  ```
  If any step raises an exception, the entire context manager exits with an automatic `ROLLBACK`. It is physically impossible in this architecture for a quota to be deducted without the corresponding diagnosis record being persisted.

---

## 5. Storage Boundary: Local SQLite vs Neon Production

| Architectural Dimension | Local / VPS Deployment (Stage) | Neon Cloud Production | Isolation Guarantee |
| :--- | :--- | :--- | :--- |
| **Engine** | SQLite 3.45+ (WAL Mode) | Serverless PostgreSQL 16 (Neon) | Completely distinct database drivers (`sqlite3` vs `asyncpg` / `psycopg2`). |
| **Storage Location** | `database/gari.db` (local disk) | AWS/GCP Hosted Cloud Endpoint | Local tests connect exclusively to local disk file paths. |
| **Connection Strings** | `file:database/gari.db` | `postgresql://...neon.tech/...` | `NEON_DATABASE_URL` is never invoked during local tests or audits. |
| **Concurrency Mechanism** | `PRAGMA journal_mode = WAL;` + `BEGIN IMMEDIATE` | PostgreSQL Row-Level Locking (`SELECT FOR UPDATE`) | Local WAL mode prevents reader/writer stalls without cloud dependencies. |
| **Production Safety Status** | Active local test environment | **STRICTLY PROTECTED (Zero writes, zero schema changes, zero network traffic)** | Verified by code audit and network isolation. |
