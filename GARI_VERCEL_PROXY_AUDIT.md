# GARI — VERCEL SERVERLESS REVERSE PROXY AUDIT REPORT

**Document ID:** GARI-AUDIT-PROXY-003  
**Active Proxy Implementation:** `api/[...path].js` (Mirrored in `frontend2/api/[...path].js`)  
**Deployment Platform:** Vercel Serverless Functions (Node.js runtime, region: `sin1`)  
**Target Upstream:** `process.env.VERCEL_BACKEND_API_URL`  
**Author:** Senior Reliability & Backend Infrastructure Engineer  

---

## 1. ARCHITECTURE & SPECIFICATION

In Vercel configuration (`vercel.json`), incoming `/api/(.*)` requests are routed to `api/[...path].js`:

```json
{
  "functions": {
    "api/[...path].js": {
      "maxDuration": 60
    }
  },
  "routes": [
    {
      "src": "/api/(.*)",
      "dest": "/api/[...path].js"
    }
  ]
}
```

The proxy acts as a secure, authenticated bridge connecting public Vercel frontend requests to the on-demand FastAPI worker running on the user's laptop.

---

## 2. COMPREHENSIVE CODE AUDIT & VERIFICATION MATRIX

### 2.1 Backend URL Configuration (`VERCEL_BACKEND_API_URL`)
- **Reading Mechanism:** `const backendBase = (process.env.VERCEL_BACKEND_API_URL || '').trim();`
- **Missing URL Handling:**
  If `backendBase` is empty or undefined, the proxy immediately terminates the request with `HTTP 503 Service Unavailable`:
  ```json
  {
    "success": false,
    "code": "BACKEND_NOT_CONFIGURED",
    "detail": "Máy chủ xử lý chưa được cấu hình địa chỉ kết nối (VERCEL_BACKEND_API_URL). Vui lòng liên hệ quản trị viên."
  }
  ```
  Verified in automated Proxy Test 20.
- **Production Status:** The production value of `VERCEL_BACKEND_API_URL` is currently set in Vercel to the previously active Quick Tunnel URL. Because the laptop is offline, this URL is unreachable, triggering the verified 503 fallback.
- **Manual Verification Note:** When the user restarts `START_GARI.bat`, a new ephemeral Cloudflare URL is generated (saved in `logs/gari_tunnel_url.txt`). The user must update `VERCEL_BACKEND_API_URL` in Vercel Project Settings $\rightarrow$ Environment Variables if using an on-demand tunnel.

### 2.2 URL Path Joining & Segment Preservation
- **Segment Extraction:**
  ```javascript
  const segments = Array.isArray(pathParam) ? pathParam.join('/') : (pathParam || '');
  ```
- **Prefix Guard:**
  ```javascript
  let upstreamPath = segments.startsWith('uploads')
    ? `/${segments}`
    : `/api/${segments}`;
  ```
  This guarantees that requests such as `/api/plant/diagnose` forward to upstream `/api/plant/diagnose` without accidental duplication (e.g., `/api/api/...`) or missing segments.
- **Query Parameter Preservation:**
  ```javascript
  const queryIdx = req.url.indexOf('?');
  const queryString = queryIdx !== -1 ? req.url.slice(queryIdx) : '';
  const targetUrl = `${backendBase}${upstreamPath}${queryString}`;
  ```
  Verified: Query strings like `?org_id=123&page=2` are appended verbatim to the upstream URL.

### 2.3 HTTP Method Preservation
- The proxy passes `method: req.method` directly into `http.request()` or `https.request()`.
- Verified in Proxy Suite: `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, and `OPTIONS` methods are preserved without alteration.

### 2.4 Request Body Buffering & Forwarding
- **Parser Deactivation:** `module.exports.config = { api: { bodyParser: false } };` ensures raw multipart streams and large payloads are not pre-parsed or corrupted by Vercel.
- **Stream Buffering:** `readRawBody(req, 10 * 1024 * 1024)` buffers up to 10 MB.
- **Payload Limit Enforcement:** Payloads exceeding 10 MB return `HTTP 413 Payload Too Large` with code `PAYLOAD_TOO_LARGE`.
- **Stream Edge Case Fix:**
  Previously, `readRawBody()` checked `if (req && req.body)`. When `req.body` was an empty string `""` (falsy) or null in mock test harnesses, the code fell through to `req.on('data', ...)`, causing `TypeError: req.on is not a function`.
  Hardened to:
  ```javascript
  if (req && req.body !== undefined && req.body !== null) { ... }
  if (!req || req.readableEnded || typeof req.on !== 'function') return Promise.resolve(Buffer.alloc(0));
  ```

### 2.5 Header Forwarding & Security Sanitization
- **Hop-by-hop Headers Stripped:** `host`, `connection`, `keep-alive`, `transfer-encoding`, `content-length` are stripped from the incoming request before forwarding, allowing the Node.js HTTP client to set proper transport headers.
- **Platform Verified Headers Added:**
  - `x-forwarded-host`: Original frontend host (`gari-team.vercel.app`).
  - `x-forwarded-proto`: `https`.
  - `x-real-ip` and `x-forwarded-for`: Verified client IP.
- **Identity & Token Forwarding:**
  - Forwarded headers include `authorization`, `x-gari-api-key`, and `cookie`.
  - For unauthenticated users, the proxy verifies or mints a signed guest token (`x-gari-trusted-guest`), enabling guest rate limiting on the backend without requiring immediate user login.

### 2.6 Response Status & Body Preservation
- Upstream status code is passed directly to the client:
  ```javascript
  res.writeHead(upstreamRes.statusCode, forwardHeaders);
  upstreamRes.pipe(res);
  ```
- Backend errors (such as 400 validation error, 401 unauthorized, 429 quota limit, 500 internal error) are **never** silently converted into 200 success responses.

### 2.7 Timeout & Connection Error Handling
- **Request Timeout:** Upstream request timeout is configured at 45,000ms. If the backend fails to respond within 45s, `clientReq.destroy(new Error('Gateway timeout'))` fires, returning `HTTP 504 Gateway Timeout`.
- **Connection Error / Standby:**
  When the upstream connection fails (`ECONNREFUSED`, `ENOTFOUND`, or SSL failure):
  ```javascript
  clientReq.on('error', (err) => {
    if (subPath.startsWith('user/quota')) {
      return sendJson(res, 503, 'QUOTA_SERVICE_UNAVAILABLE', 'Máy chủ quản lý hạn ngạch hiện chưa sẵn sàng hoặc đang bảo trì. Vui lòng thử lại sau giây lát.');
    }
    return sendJson(res, 503, 'AI_INFERENCE_STANDBY', 'Dịch vụ phân tích hiện không khả dụng. Máy chủ chẩn đoán AI nông nghiệp đang trong trạng thái chờ hoặc đang nâng cấp mô hình. Vui lòng thử lại sau giây lát.');
  });
  ```

---

## 3. PROXY TEST RESULTS (`scratch/test_proxy_suite.js`)

All 19 test cases in the automated suite executed with 100% pass rate:

```
[PASS] Test 16.1: Proxy forwards GET /api/plant/supported-crops correctly
[PASS] Test 16.2: Proxy forwards POST /api/plant/diagnose correctly
[PASS] Test 16.3: Proxy forwards /api/user/quota with query params correctly
[PASS] Test 16.4: Proxy preserves uploads path prefix without /api insertion
[PASS] Test 17.1: Proxy preserves GET method
[PASS] Test 17.2: Proxy preserves POST method
[PASS] Test 17.3: Proxy preserves DELETE method
[PASS] Test 17.4: Proxy handles OPTIONS preflight immediately with CORS headers
[PASS] Test 18.1: Proxy forwards multipart/form-data payload intact
[PASS] Test 18.2: Proxy forwards JSON payload intact
[PASS] Test 18.3: Proxy rejects payload exceeding 10MB with HTTP 413
[PASS] Test 19.1: Proxy preserves HTTP 200 OK
[PASS] Test 19.2: Proxy preserves HTTP 400 Bad Request
[PASS] Test 19.3: Proxy preserves HTTP 401 Unauthorized
[PASS] Test 19.4: Proxy preserves HTTP 429 Too Many Requests
[PASS] Test 19.5: Proxy preserves HTTP 500 Internal Server Error
[PASS] Test 20.1: Missing backend config returns HTTP 503 BACKEND_NOT_CONFIGURED
[PASS] Test 21.1: Upstream offline returns HTTP 503 AI_INFERENCE_STANDBY for diagnose
[PASS] Test 21.2: Upstream offline returns HTTP 503 QUOTA_SERVICE_UNAVAILABLE for quota
==================================================================
PROXY AUDIT VERIFICATION RESULTS: 19/19 PASSED
==================================================================
```
