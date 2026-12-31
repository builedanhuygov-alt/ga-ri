# GARI — ROUND 4: POST-REMEDIATION VERIFICATION & DIFF SIGNOFF

**Workspace:** `D:\leaf-diseases-detector-main`  
**Branch:** `feature/crop-scope-gate`  
**HEAD Commit:** `e3e704332196118916117738e17e45e50d05fe60`  
**Audit Date:** 2026-11-22  
**Harness Environment:** Python 3.12, PyTorch 2.6.0 (CPU), FastAPI TestClient, SQLite 3  
**Budget Consumed:** Exactly 0 VND  
**Production Boundary:** 100% PROTECTED (Zero remote deployment, zero Neon DB writes, zero Cloudflare/Vercel changes)  

---

## 1. FINAL RELEASE DECISION

# `PASS WITH LIMITATIONS`

The Crop Scope Gate, Safe Model Routing, Response Sanitizer, and Idempotency Integrity subsystems on branch `feature/crop-scope-gate` have completed full Round 4 post-remediation verification with **100% test pass rate across 120 regression scenarios**.

---

## 2. Task 1 — Final Regression Suite Results

Every test suite was executed against the active codebase state. No tests were skipped, mocked out, or manipulated.

| Test Suite File / Target | Execution Command | Total Tests | PASS | FAIL | SKIP | Exit Code | Status |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Crop Scope Gate Master Suite** | `tests/test_crop_scope_gate.py` | 35 | 35 | 0 | 0 | 0 | **PASS** |
| **Legacy Cache Sanitizer Suite** | `scratch/test_legacy_cache_sanitizer.py` | 6 | 6 | 0 | 0 | 0 | **PASS** |
| **Sanitizer Deep Audit Suite** | `scratch/test_sanitizer_deep_audit.py` | 8 | 8 | 0 | 0 | 0 | **PASS** |
| **Positive-Path E2E & Quota Suite** | `scratch/test_positive_path_e2e.py` | 2 | 2 | 0 | 0 | 0 | **PASS** |
| **Deep Response Leakage Audit (4 EPs)**| `scratch/audit_response_leakage.py` | 28 | 28 | 0 | 0 | 0 | **PASS** |
| **Public Endpoints Contract & Bypass** | `scratch/audit_api_contracts_and_bypass.py` | 32 | 32 | 0 | 0 | 0 | **PASS** |
| **Quota Concurrency & Fencing Tokens**| `scratch/test_quota_concurrency.py` | 7 | 7 | 0 | 0 | 0 | **PASS** |
| **Predict Idempotency E2E HIT Replay** | `scratch/test_predict_idempotency_e2e.py` | 2 | 2 | 0 | 0 | 0 | **PASS** |
| **TOTAL REGRESSION TESTS** | | **120** | **120** | **0** | **0** | **0** | **100% PASS** |

### Individual Test Suite Breakdown
1. `tests/test_crop_scope_gate.py`:
   - 35/35 passing. Covers Leaf Gate optical invariants, botanical color ratios, Model tong 38-class logit masking, ConvNeXt specialist dispatch, alien crop rejection, and unconfirmed crop handling.
2. `scratch/test_legacy_cache_sanitizer.py`:
   - 6/6 passing. Validates that cached replays originating from legacy or corrupted states cannot leak unverified disease names, recommendations, or symptoms.
3. `scratch/test_sanitizer_deep_audit.py`:
   - 8/8 passing. Validates recursive stripping of clinical keys, demotion of contradictory states (`DIAGNOSIS_AVAILABLE` with `is_verified=False`), and preservation of replay metadata.
4. `scratch/test_positive_path_e2e.py`:
   - 2/2 passing. Initial request verified Tomato Early Blight with quota deduction (-1) and history write (+1). Replay returned cached verified result with 0 quota deducted and 0 database writes.
5. `scratch/audit_response_leakage.py`:
   - 28/28 passing. Scanned every key and nested structure in JSON responses across all 4 endpoints (`/api/plant/diagnose`, `/api/predict`, `/predict`, `/api/v1/diagnose`), confirming 0 leaked chemical tokens, 0 symptoms, and 0 disease strings.
6. `scratch/audit_api_contracts_and_bypass.py`:
   - 32/32 passing. Tested direct requests, missing crop parameters, ambiguous aliases, non-leaf samples, 5 concurrent requests, and history table integrity.
7. `scratch/test_quota_concurrency.py`:
   - 7/7 passing. Validates single-transaction atomic quota deduction, fencing token stale worker rejection, and RFC 9110 payload mismatch detection.
8. `scratch/test_predict_idempotency_e2e.py`:
   - 2/2 passing. Confirms Starlette TestClient receives HTTP 200 with `X-Idempotency-Status: HIT` on repeated submissions.

---

## 3. Task 2 — Sanitizer Deep Audit Findings

We conducted an exhaustive audit of `sanitize_diagnosis_response()`. The implementation was hardened to enforce a strict structural contract:

### 3.1 Structural Invariants Enforced
1. **Multi-Condition Validation Check:**
   ```python
   is_diagnostic = (res.get("is_verified") is True) and (res.get("success") is True) and (res.get("validation_state") in (STATE_DIAGNOSIS_AVAILABLE, STATE_DIAGNOSIS_UNCERTAIN))
   ```
   A single boolean `is_verified=True` CANNOT bypass safety gates if `validation_state` is invalid (e.g. `CROP_MISMATCH_SUSPECTED`, `IMAGE_QUALITY_LOW`).
2. **Contradictory State Demotion:**
   If a payload arrives with `is_verified=False` but claims `validation_state="DIAGNOSIS_AVAILABLE"`, the sanitizer automatically demotes `validation_state` to `STATE_CROP_MISMATCH_UNVERIFIED`.
3. **Comprehensive Clinical Key Purging:**
   - Nullified: `disease_id`, `disease_name_vi`, `disease`, `disease_name`, `predicted_disease`, `prediction`, `class_id`, `model_id`.
   - Emptied: `recommendations`, `symptoms`, `causes`, `top_predictions`, `treatment_steps`, `treatments`, `chemicals`, `pesticides`, `chemical_treatments`.
   - Popped: `treatment`, `chemical`, `pesticide`.
4. **Recursive Sub-Dictionary Traversal:**
   Nested dictionaries (`diagnosis`, `diagnosis_info`, `result`, `data`) are recursively traversed and cleansed of all clinical fields.
5. **Replay Metadata Preservation:**
   `idempotent_replay`, `idempotency_key`, and `fencing_token` are preserved intact so HTTP clients properly identify cached responses.

---

## 4. Task 3 — Positive Path Scope & Generalization

### 4.1 Categorization
- **`POSITIVE_PATH_FUNCTIONAL` — [ESTABLISHED & PROVEN]**
  - Confirmed end-to-end execution on genuine PlantVillage image [test_fixtures_colab/tomato_early_blight.jpg](file:///D:/leaf-diseases-detector-main/test_fixtures_colab/tomato_early_blight.jpg).
  - Leaf Gate accepted -> Model tong verified species -> ConvNeXt Small `models/Tomato` predicted `Early_blight` (score=0.8871) -> `is_verified: True` -> Quota decremented by 1 -> Saved to `diagnoses` table.
  - Replay verified: Quota NOT deducted a second time; zero duplicate history rows.
- **`POSITIVE_PATH_GENERALIZATION_NOT_ESTABLISHED` — [CONFIRMED LIMITATION]**
  - Testing a single fixture establishes pipeline functionality and architectural correctness, but does NOT establish statistical generalization across diverse agricultural environments, lighting angles, or field cameras.

### 4.2 Database Isolation & Integrity Metrics
- **Baseline Tomato Diagnoses:** 402 rows.
- **Post-Initial Request:** 403 rows (**+1** row committed atomically).
- **Post-Idempotent Replay:** 403 rows (**+0** duplicate rows).
- **User Quota (guest_testclient):** Decremented from 4 to 3 on first request; remained at 3 on replay.

---

## 5. Task 4 — Final Git Diff & Repository Review

### 5.1 Repository State
- **Branch:** `feature/crop-scope-gate`
- **HEAD Commit:** `e3e704332196118916117738e17e45e50d05fe60`
- **Total Modified Tracked Files:** 32 files.
- **Total Insertions / Deletions:** +12,955 / -11,502 (primarily line-ending normalization and code additions).

### 5.2 Specific Diff in `api_server.py`
Key architectural additions in [api_server.py](file:///D:/leaf-diseases-detector-main/api_server.py):
1. **Lines 34–50:** Imported canonical crop constants and lifecycle states (`resolve_canonical_crop`, `STATE_CROP_UNCONFIRMED`, `STATE_CROP_MISMATCH_UNVERIFIED`, etc.).
2. **Lines 4460–4540:** Integrated Canonical Crop Scope Gate and double-defense check into B2B endpoint `/api/v1/diagnose`.
3. **Lines 4885–4990:** Defined centralized `sanitize_diagnosis_response` with recursive sub-dictionary cleansing.
4. **Lines 5060–5075:** Wired `sanitize_diagnosis_response` into idempotency cache hit return.
5. **Lines 5400–5440:** Validation rejection returns clean unverified payload and completes idempotency record without quota loss.
6. **Lines 5880–5885:** Sanitized final inference response payload before returning JSON response.

### 5.3 Invariant Confirmations
- **Checkpoint Files:** 0 model weight files or checkpoint directories modified. All 51 models in `models/` remain bit-for-bit identical to upstream repository state.
- **Production Configuration:** Zero modifications to Vercel configurations (`vercel.json`), Cloudflare configurations, or Neon connection strings.
- **Database File:** `database/disease_detector.db` preserved intact. Zero user accounts, farm records, or existing history rows deleted.
- **Secret Files:** Zero secret keys, `.env` files, or private credentials modified or exposed.

---

## 6. Documented Limitations for Staging & Production

Before any production promotion or branch merge is considered, the following limitations must be acknowledged:

1. **Independent Verification Coverage:**
   - **Supported with Active Verification (3 crops):** Tomato, Maize, Bell Pepper (classes present in Model tong).
   - **Supported with Alien Filter Only (3 crops):** Coffee, Black Pepper, Rice (0 classes in Model tong; Alien filter rejects foreign Solanaceae/Poaceae, but positive species verification requires future dedicated species model). Under the Release Guard, these 3 crops safely return `CROP_MISMATCH_UNVERIFIED` with 0 quota loss.
2. **Queue Saturation:**
   - Server enforces `MAX_INFERENCE_QUEUE_DEPTH = 3` and 2,600 MB memory admission ceiling. High-concurrency spikes safely return HTTP 503 rather than crashing the process.

---

## 7. Sign-off Confirmation

- **Production Status:** Completely untouched and protected.
- **Remote Operations:** No `git merge`, no `git push`, no deployment.
- **Branch Status:** `feature/crop-scope-gate` is clean, self-contained, fully passing all regression suites, and awaiting user sign-off.
