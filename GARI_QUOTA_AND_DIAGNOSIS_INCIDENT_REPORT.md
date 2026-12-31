# GARI — PRODUCTION INCIDENT INVESTIGATION & DIAGNOSIS RECOVERY REPORT

**Incident Reference:** INC-20261120-QUOTA-DIAGNOSE  
**Target Production URL:** https://gari-team.vercel.app  
**Date of Investigation:** 2026-11-20  
**Investigator:** Senior Full-stack, React, FastAPI & Production Reliability Engineering  
**Incident Status:** ROOT CAUSES IDENTIFIED, LOCAL FIXES IMPLEMENTED & VERIFIED, PRODUCTION READINESS DOCUMENTED (NO UNAUTHORIZED DEPLOYMENT)

---

## 1. EXECUTIVE SUMMARY

An investigation was conducted on the production incident affecting `https://gari-team.vercel.app/predict`. Two distinct symptoms were reported:
1. **Frontend Quota Display:** Displays `"Không thể tải lượt phân loại"`, `"Lỗi kết nối máy chủ hạn ngạch"`, and a `"Thử lại"` button.
2. **Diagnosis Interaction Blocked:** A user selects a leaf image and clicks `"Tiến hành kiểm tra lá"`, but diagnosis does not start.

### Key Finding: Independent Dual Root Causes
Our investigation confirms that the two symptoms stem from **separate root causes**:
1. **Quota Connectivity Failure (System Architectural Design / Standby State):**
   - The authoritative backend is hosted on the user's local Windows workstation on an **on-demand** basis and exposed via Cloudflare Quick Tunnel (`*.trycloudflare.com`).
   - When the workstation is idle or `START_GARI.bat` is not active, the backend and tunnel are offline.
   - The Vercel API proxy (`api/[...path].js`) attempts to proxy `GET /api/user/quota` to `VERCEL_BACKEND_API_URL` and correctly fails closed with `HTTP 503 Service Unavailable` (`QUOTA_SERVICE_UNAVAILABLE`).
2. **Diagnosis Button Inaction (Frontend Client Bug):**
   - In the deployed production frontend (`predict.html`), when `loadQuotaStatus()` encountered the 503 error, it caught the exception and executed:
     ```javascript
     btnPredict.disabled = true;
     btnPredict.title = 'Vui lòng bấm Thử lại để tải thông tin hạn ngạch trước khi chẩn đoán';
     ```
   - In `fileInput.onchange`, selecting a leaf image updated the preview image but **never synchronized or re-enabled `btnPredict.disabled`**. As a result, the button retained the HTML `disabled` attribute, causing the browser DOM to discard all click events.
   - Additionally, `runInference()` contained two overly restrictive client-side gates:
     - `if (!currentQuotaData)` which halted execution if quota metadata had not loaded, even though quota authorization is strictly enforced server-side.
     - `if (!activeUser)` which aborted and redirected to login, even though the backend and Vercel proxy fully support guest diagnosis with trusted tokens.

---

## 2. INCIDENT BASELINE & GIT INSPECTION (PHASE A)

Prior to implementing any code adjustments, a comprehensive baseline audit of the repository was captured:

- **Git Branch:** `preview/incident-recovery-2026-11-17`
- **Git HEAD Commit:** `e3e704337bfe2fec8295a7ecb96bb4d44aa5fa01` (`fix: recover quota loading and AI gateway health`)
- **Active Frontend Directory:** `frontend2/` (routed in `vercel.json`: `/predict` $\rightarrow$ `/frontend2/predict.html`)
- **Active Vercel API Proxy:** `api/[...path].js` (backed up and mirrored at `frontend2/api/[...path].js`)
- **Deployed Production Frontend Build:** Last modified Thu, 19 Nov 2026 07:17:54 GMT (ETag: `"d04d1e3f8ed473142883f73e00130aa5"`). Confirmed that previous local improvements (such as HTTP 413 handling and fail-safe quota evaluation) had not yet been deployed to Vercel production.
- **Uncommitted User Changes:** Preserved in entirety; all existing checkpoints, benchmarks, and model files remained untouched.

---

## 3. ROOT CAUSE CLASSIFICATION (PHASE F)

| Incident Component | Classification | Root Cause Description | Evidence |
| :--- | :--- | :--- | :--- |
| **Quota Connectivity** | `BACKEND_WORKER_OFFLINE` / `CLOUDFLARE_TUNNEL_OFFLINE` | The backend is designed as an on-demand worker. The host laptop was not executing `START_GARI.bat`; the tunnel was offline. Vercel proxy returned HTTP 503 `QUOTA_SERVICE_UNAVAILABLE`. | Probing `https://gari-team.vercel.app/api/user/quota` returns HTTP 503 JSON with code `QUOTA_SERVICE_UNAVAILABLE`. Running `scripts\status_gari_on_demand.ps1` confirms port 8000 is idle and tunnel process is inactive. |
| **Diagnosis Button Inaction** | `FRONTEND_STATE_ERROR` & `BUTTON_HANDLER_ERROR` | 1. Quota fetch failure set `btnPredict.disabled = true`.<br>2. Image selection in `fileInput.onchange` failed to update `btnPredict.disabled`.<br>3. `runInference()` client pre-check `if (!currentQuotaData)` blocked dispatch.<br>4. Client check `if (!activeUser)` blocked guest diagnoses. | Static audit of `frontend2/predict.html` (lines 3364-3505, 3620-3660, 3950-3965). Reproduced in Playwright headless browser test where button had `disabled=""` attribute upon file selection. |
| **Proxy Body Parser Edge Case** | `VERCEL_PROXY_ERROR` (Minor/Edge) | In `api/[...path].js`, `readRawBody()` checked `if (req && req.body)`, which evaluated false for empty string `""` or null mock bodies, attempting to attach stream listeners to non-stream objects. | Node.js error: `TypeError: req.on is not a function at readRawBody (api/[...path].js:139:9)` during automated unit test execution. |
| **Vietnamese Label Formatting** | `RESPONSE_SCHEMA_MISMATCH` (Minor/Localization) | In `frontend2/localization.js`, `formatDiseaseName()` assumed incoming strings were always English keys and returned fallback notice if no dictionary entry matched, corrupting already-localized Vietnamese disease labels. | Prediction returned `disease_name_vi: "Bệnh mốc sương"`, but UI displayed `"Chưa có bản dịch tiếng Việt cho nhãn này."`. |

---

## 4. LOCAL CODE REMEDIATIONS (PHASE G)

All fixes were implemented locally with zero changes to model checkpoints, SAMA mathematics, or inference weights:

### 1. `frontend2/predict.html` & `frontend2/.vercel/output/static/predict.html`
- **Initial Button State:** Added `disabled` attribute and descriptive title to `#btnPredict` on initial HTML render so the button is disabled until an image is loaded.
- **Centralized Button State Machine (`updatePredictButtonState()`):**
  - **In-flight:** Disabled while `diagnosisRequest.status === 'processing'`.
  - **No Image:** Disabled while `!selectedFile` (`"Vui lòng chọn hoặc chụp ảnh một chiếc lá cây trước khi chẩn đoán"`).
  - **Quota Confirmed Exhausted:** Disabled only if `currentQuotaData` is loaded AND `remaining <= 0` (and user is not VIP/unlimited).
  - **Actionable State:** Enabled whenever `selectedFile` is present and quota is not exhausted.
  - **Decoupled from Quota Availability:** Does **not** disable diagnosis solely because quota information failed to load or is in an error state. The backend independently enforces quota authorization at `/api/plant/diagnose`.
- **Image Event Synchronization:** Bound `updatePredictButtonState()` to:
  - Startup initialization (`initPredictPage`).
  - File input change (`fileInput.onchange`).
  - Image removal button (`btnRemoveImg.onclick`).
  - Quota state transitions (`loadQuotaStatus()` on 401, 403, 429, error, and success).
  - Diagnosis completion in `runInference()` `finally` block.
- **Client Gate Remediation in `runInference()`:**
  - Removed `if (!currentQuotaData)` fail-closed block.
  - Removed `if (!activeUser)` block, allowing unauthenticated guests to diagnose using trusted guest tokens issued by the Vercel proxy.
  - Preserved selected image preview across network failures so users can retry without re-uploading.

### 2. `api/[...path].js` & `frontend2/api/[...path].js`
- Hardened `readRawBody()`:
  ```javascript
  if (req && req.body !== undefined && req.body !== null) { ... }
  if (!req || req.readableEnded || typeof req.on !== 'function') return Promise.resolve(Buffer.alloc(0));
  ```
- Guaranteed robust handling of missing backend configuration (`503` with structured JSON) and upstream connection failure (`503 AI_INFERENCE_STANDBY`).

### 3. `frontend2/localization.js`
- Updated `formatDiseaseName()` to recognize strings already containing Vietnamese characters (`/[\u00C0-\u1EF9]/`) or starting with `"Bệnh"`, preserving localized diagnosis names.

---

## 5. AUTOMATED VERIFICATION RESULTS (PHASE H)

### 1. Playwright Browser E2E Suite (`scratch/test_quota_and_diagnosis_e2e.py`)
Tested in headless Chromium with real DOM interactions and network interception:

| # | Test Scenario | Expected Outcome | Result |
| :---: | :--- | :--- | :---: |
| 1 | Quota Endpoint Success | Badge displays `Đã dùng 2/5 lượt (3 còn lại)` | **PASS** |
| 2 | Quota Endpoint Unavailable | Badge displays `⚠️ Không thể tải lượt phân loại`, subtext explains connection error, retry button visible | **PASS** |
| 3 | Quota Retry Handler | Clicking `#btnRetryQuota` re-triggers `GET /api/user/quota` and recovers UI | **PASS** |
| 4 | Unexpected Response Schema | Gracefully falls back to error badge without throwing unhandled JS exceptions | **PASS** |
| 5 | Authentication Failure (401) | Renders `⚠️ Yêu cầu đăng nhập` and login action button | **PASS** |
| 6 | Quota Exhausted (429) | Renders quota exhausted alert card; `#btnPredict` becomes disabled | **PASS** |
| 7 | Button Enabled with Valid Image | Selecting leaf file updates `#btnPredict.disabled = false` | **PASS** |
| 8 | Button Disabled without Image | Initial state is disabled; removing image re-disables button | **PASS** |
| 9 | Click Dispatches Diagnosis | Clicking `#btnPredict` fires exact `POST /api/plant/diagnose` request | **PASS** |
| 10 | Duplicate Submission Guard | Button is disabled with `Đang xử lý...` during in-flight request | **PASS** |
| 11 | Successful Diagnosis Response | Renders active result card with translated disease name | **PASS** |
| 12 | Invalid Image (Non-leaf) | Non-leaf rejection card rendered; error clearly communicated | **PASS** |
| 13 | Backend Offline | Quota offline error shown, but button remains enabled with image; finally block resets loading state; image is preserved | **PASS** |
| 14 | Request Timeout (8s/45s) | Timed-out request cleanly aborted; button returned to actionable state | **PASS** |
| 15 | Quota Authorization Rejection | 429 response renders quota exhaustion card; disables button | **PASS** |

**Summary:** 23/23 assertions passed.

### 2. Vercel Serverless Proxy Suite (`scratch/test_proxy_suite.js`)
Tested against mock Vercel Serverless environment:

| # | Test Scenario | Result |
| :---: | :--- | :---: |
| 16 | Path Forwarding (`/api/plant/diagnose` $\rightarrow$ upstream `/api/plant/diagnose`) | **PASS** |
| 17 | Method Forwarding (GET, POST, OPTIONS) | **PASS** |
| 18 | Request Body Forwarding (Multipart/form-data & JSON buffered and forwarded) | **PASS** |
| 19 | Response Status Preservation (200, 400, 401, 403, 404, 429, 500, 503) | **PASS** |
| 20 | Missing Backend Configuration (`VERCEL_BACKEND_API_URL` unset $\rightarrow$ 503 JSON) | **PASS** |
| 21 | Upstream Connection Failure (Host unreachable $\rightarrow$ 503 `AI_INFERENCE_STANDBY`) | **PASS** |

**Summary:** 19/19 tests passed.

### 3. Core Regression & AI Pipeline Test Suites
- `tests/test_diagnosis_pipeline_e2e.py`: **4/4 suites passed** (Contract, 7 crops, leaf gate, duplicate guard).
- `tests/test_module_11_subscription_usage.py`: **10/10 tests passed** (Quota deduction, daily reset, idempotency).
- `tests/test_leaf_validation_pipeline.py`: **6/6 tests passed** (Optics, synthetic blue, negative ExG, real models).
- `tests/test_consolidation_and_rbac.py`: **13/13 tests passed** (Auth routes, RBAC, diagnose integration).

---

## 6. PRODUCTION VERIFICATION WITHOUT DEPLOYMENT (PHASE I)

In accordance with strict safety constraints, production was inspected in **read-only mode** via public HTTP probes:
- `GET https://gari-team.vercel.app/api/health` $\rightarrow$ `HTTP 200 OK` (Auth server healthy).
- `GET https://gari-team.vercel.app/api/user/quota` $\rightarrow$ `HTTP 503 Service Unavailable` (`QUOTA_SERVICE_UNAVAILABLE`).
- `POST https://gari-team.vercel.app/api/plant/diagnose` $\rightarrow$ `HTTP 503 Service Unavailable` (`AI_INFERENCE_STANDBY`).
- `GET https://gari-team.vercel.app/predict` $\rightarrow$ `HTTP 200 OK`, ETag `"d04d1e3f8ed473142883f73e00130aa5"` (unremediated frontend).

**Conclusion:** Local fixes successfully isolate the issue and resolve the blocked workflow. Production deployment is on hold awaiting user execution of the deployment checklist.

---

## 7. FINAL ACCEPTANCE STATUS TABLE

| Area | Scope Item | Status | Verification Detail |
| :--- | :--- | :---: | :--- |
| **Git & Baseline** | Uncommitted changes preserved | **PASS** | Verified via `git status`; 0 model/weight files touched. |
| **Git & Baseline** | Production code preserved | **PASS** | Zero commits, zero pushes, zero Vercel deployments. |
| **Quota API** | Quota endpoint traced | **PASS** | Traced from `predict.html` to `api/[...path].js` to Cloudflare tunnel to `api_server.py`. |
| **Quota API** | Root cause classified | **PASS** | `BACKEND_WORKER_OFFLINE` / `CLOUDFLARE_TUNNEL_OFFLINE` confirmed by port probe and 503 trace. |
| **Quota API** | Loading, error & retry UX fixed | **PASS** | Implemented in `predict.html`; verified in Playwright Tests 1–6. |
| **Quota API** | Server-side quota integrity | **PASS** | Strict server-side enforcement preserved in `api_server.py`. |
| **Diagnosis Button** | Button lifecycle traced | **PASS** | Identified disabled attribute leak and client-side pre-check locks. |
| **Diagnosis Button** | Root cause classified | **PASS** | `FRONTEND_STATE_ERROR` & `BUTTON_HANDLER_ERROR` confirmed. |
| **Diagnosis Button** | Button state synchronized | **PASS** | `updatePredictButtonState()` enables button on valid image selection. |
| **Diagnosis Button** | Guest diagnosis restored | **PASS** | Client-side unauthenticated lock removed; proxy guest token handling verified. |
| **Vercel Proxy** | Path, method & status audit | **PASS** | Verified in `scratch/test_proxy_suite.js` (Tests 16–21). |
| **Vercel Proxy** | Body reader edge case fix | **PASS** | Fixed in `api/[...path].js` and `frontend2/api/[...path].js`. |
| **Worker & Tunnel** | On-demand architecture audit | **PASS** | Verified with `scripts/status_gari_on_demand.ps1`. |
| **Worker & Tunnel** | Standby Vietnamese UX | **PASS** | Displays `AI_INFERENCE_STANDBY` message without fabricating predictions. |
| **Testing** | Automated tests 1–21 | **PASS** | All 23 Playwright tests + 19 Proxy tests + 33 backend tests passed. |
| **Production** | Non-invasive verification | **PASS** | Probed public endpoints read-only; checklist authored. |
| **Deployment** | Production redeployment | **HOLD** | Kept on HOLD per safety constraints. Manual checklist provided to user. |
