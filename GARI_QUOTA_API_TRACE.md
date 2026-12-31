# GARI — QUOTA API END-TO-END TRACE & AUDIT REPORT

**Document ID:** GARI-TRACE-QUOTA-001  
**Scope:** Complete lifecycle of the Quota Retrieval API request  
**Target Environment:** Production (`https://gari-team.vercel.app`) vs. Local Workstation  
**Author:** Senior Full-stack & Reliability Engineering  

---

## 1. COMPONENT & FRONTEND IMPLEMENTATION

In the active frontend (`frontend2/predict.html`), quota status is managed by `loadQuotaStatus()`.

### 1.1 Specification Summary
- **Function:** `async function loadQuotaStatus()`
- **Invocation Triggers:**
  - Page startup in `initPredictPage()` via `Promise.all([loadSupportedCrops(), loadDiagnosisContexts(), loadQuotaStatus()])`.
  - Manual refresh icon click: `#btnRefreshQuota.onclick`.
  - Quota failure retry button: `#btnRetryQuota.onclick`.
  - Organization context switch: `#activeOrgSelector.onchange`.
- **Target Endpoint:** `/api/user/quota` (with optional query parameter `?org_id=...`).
- **HTTP Method:** `GET`.
- **Request Headers:**
  - Retrieved from `window.gariAuth ? window.gariAuth.getAuthHeaders() : {}`.
  - Includes `Authorization: Bearer <token>` when signed in.
  - Automatically omits `Content-Type` for GET requests to prevent unnecessary preflight.
  - Passes `credentials: 'include'` for cookie-based session verification (`gari_session`, `gari_token`).
- **Timeout Management:**
  - Managed via an explicit `AbortController` bounded by an 8,000ms timer (`setTimeout(..., 8000)`).
  - Any prior in-flight quota request is aborted before initiating a new one to prevent race conditions.
- **Loading State:**
  - Badge pill (`#quotaBadgePill`) displays `<span class="status-dot"></span> Đang tải lượt...` with `.pill-outline` class.
  - Subtext (`#quotaSubText`) displays `"Đang đồng bộ hạn mức chẩn đoán..."`.
  - Progress bar (`#quotaProgressBar`) displays initial 30% width.
- **Response Schema Expected:**
  ```json
  {
    "success": true,
    "quota": {
      "quota_limit": 5,
      "used_count": 0,
      "remaining": 5,
      "is_vip": false,
      "resets_in_human": "24 giờ",
      "plan_type": "free"
    }
  }
  ```
- **Error Handling & Retry:**
  - Catches network errors, timeouts, or non-200 responses.
  - Maps HTTP 401/403 to `"⚠️ Yêu cầu đăng nhập"` with a `"Đăng nhập"` CTA button.
  - Maps HTTP 429 to `"⚠️ Giới hạn tần suất"` with a `"Thử lại"` button.
  - Maps HTTP 503 or network exceptions to `"⚠️ Không thể tải lượt phân loại"` with subtext `"Lỗi kết nối máy chủ hạn ngạch"` and dynamically mounts `<button id="btnRetryQuota">Thử lại</button>`.
  - Retry button is bound directly: `btnRetry.onclick = () => loadQuotaStatus();`.

---

## 2. END-TO-END LAYER-BY-LAYER REQUEST TRACE

The request follows the 5-tier architecture:

```mermaid
sequenceDiagram
    autonumber
    actor User as User Browser (predict.html)
    participant Proxy as Vercel Serverless Proxy (api/[...path].js)
    participant CF as Cloudflare Quick Tunnel (*.trycloudflare.com)
    participant FastAPI as Local Backend (api_server.py:8000)
    participant Quota as SQLite Quota Service (gari_quota.py)

    User->>Proxy: GET /api/user/quota (credentials: include)
    alt Worker Offline (Laptop Idle / START_GARI not active)
        Proxy--xCF: Forward request to VERCEL_BACKEND_API_URL
        Note over Proxy: Cloudflare DNS NXDOMAIN / Connection Refused / 530
        Proxy-->>User: HTTP 503 Service Unavailable (QUOTA_SERVICE_UNAVAILABLE)
        Note over User: UI catches 503: Displays "Lỗi kết nối máy chủ hạn ngạch"
    else Worker Online (START_GARI active)
        Proxy->>CF: Forward request with x-forwarded-host & auth headers
        CF->>FastAPI: Ingress HTTP request to 127.0.0.1:8000
        FastAPI->>Quota: Execute gari_quota.get_user_quota_summary()
        Quota-->>FastAPI: Return QuotaSummary record
        FastAPI-->>CF: HTTP 200 OK {success: true, quota: {...}}
        CF-->>Proxy: HTTP 200 OK
        Proxy-->>User: HTTP 200 OK (Passes through body & status)
        Note over User: UI renders "Đã dùng 0/5 lượt (5 còn lại)"
    end
```

### Detailed Layer Diagnostics

#### Tier 1: React / Vanilla JS UI (`predict.html`)
- **Request URL:** `https://gari-team.vercel.app/api/user/quota`
- **Method:** `GET`
- **Headers:** `Accept: */*`, `User-Agent: Mozilla/5.0...`, `Cookie: ...`
- **Status in Incident:** `HTTP 503 Service Unavailable`
- **Response Body:**
  ```json
  {
    "success": false,
    "code": "QUOTA_SERVICE_UNAVAILABLE",
    "detail": "Máy chủ quản lý hạn ngạch hiện chưa sẵn sàng hoặc đang bảo trì. Vui lòng thử lại sau giây lát."
  }
  ```
- **Observed Bug in Deployed Frontend:**
  When the 503 response was received, the catch block executed:
  ```javascript
  btnPredict.disabled = true;
  btnPredict.title = 'Vui lòng bấm Thử lại để tải thông tin hạn ngạch trước khi chẩn đoán';
  ```
  This mistakenly locked the primary user diagnosis action simply because an informational quota badge failed to load.

#### Tier 2: Vercel Serverless API Proxy (`api/[...path].js`)
- **Configuration:** Reads `process.env.VERCEL_BACKEND_API_URL`.
- **Target Construction:**
  - Prefix routing maps `/api/user/quota` $\rightarrow$ `${backendBase}/api/user/quota`.
- **Observed Behavior during Incident:**
  - `VERCEL_BACKEND_API_URL` points to an on-demand Cloudflare tunnel URL (e.g. `https://random-words.trycloudflare.com`).
  - Because `cloudflared.exe` was stopped on the local laptop, the HTTPS connection to Cloudflare failed with `ECONNREFUSED` or Cloudflare 530 / DNS resolution failure.
  - The proxy gracefully trapped the exception and executed:
    ```javascript
    if (subPath.startsWith('user/quota')) {
      return sendJson(res, 503, 'QUOTA_SERVICE_UNAVAILABLE', 'Máy chủ quản lý hạn ngạch hiện chưa sẵn sàng hoặc đang bảo trì. Vui lòng thử lại sau giây lát.');
    }
    ```
  - **Verdict:** The proxy behaved strictly according to specification.

#### Tier 3: Cloudflare Quick Tunnel
- **Mechanism:** Cloudflare Quick Tunnels do not have static addresses; each run of `cloudflared.exe tunnel --url http://127.0.0.1:8000` generates an ephemeral URL.
- **Incident State:** Tunnel process was OFFLINE.

#### Tier 4: FastAPI Server (`api_server.py:8000`)
- **Endpoint Implementation:**
  ```python
  @app.get("/api/user/quota", response_model=QuotaStatusResponse)
  async def get_user_quota_endpoint(
      request: Request,
      current_user: Optional[User] = Depends(get_optional_current_user),
      org_id: Optional[str] = Query(None)
  ):
      ...
  ```
- **Incident State:** Server was OFFLINE (Port 8000 was free, consuming 0 MB RAM).

#### Tier 5: Quota Service (`gari_quota.py`)
- **Storage:** SQLite table `user_quotas` / `system_settings`.
- **Incident State:** Database file `database/disease_detector.db` verified intact with zero integrity corruption.

---

## 3. ROOT CAUSE DETERMINATION

| Possible Cause | Investigated? | Verdict | Evidence |
| :--- | :---: | :---: | :--- |
| Quota endpoint does not exist | Yes | **NO** | Exists in `api_server.py` at `/api/user/quota` line 790. |
| Incorrect HTTP route | Yes | **NO** | Route `/api/user/quota` matches frontend and proxy. |
| Incorrect HTTP method | Yes | **NO** | `GET` is expected by backend and dispatched by frontend. |
| Incorrect proxy path mapping | Yes | **NO** | Proxy forwards `/api/user/quota` to `/api/user/quota` without path drift. |
| Blocked by authentication | Yes | **NO** | Endpoint uses `get_optional_current_user`, gracefully falling back to IP/guest limits if unauthenticated. |
| Blocked by CORS | Yes | **NO** | Proxy injects `Access-Control-Allow-Origin: *` headers. |
| Backend unreachable (Offline) | Yes | **YES** | Laptop worker was in standby; tunnel was inactive. |
| Response schema mismatch | Yes | **NO** | Schema `{ success: true, quota: {...} }` matches frontend expectation. |
| Backend server exception | Yes | **NO** | Backend unit tests pass 10/10 when started. |

---

## 4. REMEDIATION & VERIFICATION

1. **Decoupled Quota Loading from Diagnosis:**
   In `frontend2/predict.html`, `loadQuotaStatus()` was updated to never disable `#btnPredict` on network or 503 errors. Diagnosis is only disabled when the backend has explicitly returned `remaining <= 0` and `is_vip: false`.
2. **Robust Retry Button:**
   `#btnRetryQuota` reliably re-dispatches `loadQuotaStatus()`, which cancels stale controllers, displays the loading indicator, and updates the badge upon recovery.
3. **Automated Verification:**
   - Playwright Test 1 (Success): Verified badge displays count.
   - Playwright Test 2 (Unavailable): Verified 503 renders Vietnamese explanation and retry button.
   - Playwright Test 3 (Retry): Verified clicking retry successfully fetches new quota.
   - Playwright Test 4 (Malformed Schema): Verified safe fallback without throwing unhandled exceptions.
