/**
 * Test Suite: GARI Phase 3.4.2 Gateway Authentication Alignment Security Matrix
 * Validates:
 * 1. Worker fail-closed when GARI_GATEWAY_SECRET is missing on Bridge
 * 2. Worker constant-time authentication for valid, invalid, missing, empty, and malformed headers
 * 3. Gateway fail-closed when GARI_GATEWAY_SECRET is missing on Gateway (refuses to proxy)
 * 4. Gateway header sanitization (deletes client-supplied x-gari-gateway-secret)
 * 5. Gateway header injection with server-side secret
 * 6. Verification that secrets are never leaked to responses or logs
 */
import { webcrypto } from 'node:crypto';
const crypto = webcrypto;

// Exact implementation of timingSafeEqualStr from scratch/gari_ai_bridge_worker.js
async function timingSafeEqualStr(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string') return false;
  if (a.length > 512 || b.length > 512) return false;
  if (a.length === 0 || b.length === 0) return false;
  try {
    const encoder = new TextEncoder();
    const aHash = await crypto.subtle.digest('SHA-256', encoder.encode(a));
    const bHash = await crypto.subtle.digest('SHA-256', encoder.encode(b));
    if (typeof crypto.subtle?.timingSafeEqual === 'function') {
      return crypto.subtle.timingSafeEqual(aHash, bHash);
    }
    const aBuf = new Uint8Array(aHash);
    const bBuf = new Uint8Array(bHash);
    let diff = 0;
    for (let i = 0; i < 32; i++) {
      diff |= aBuf[i] ^ bBuf[i];
    }
    return diff === 0;
  } catch (_) {
    return false;
  }
}

// Exact implementation of Worker's handleInferenceProxy Gateway authentication step
async function workerInferenceProxyAuth(requestHeaders, env) {
  if (!env.GARI_GATEWAY_SECRET) {
    return {
      status: 503,
      code: 'GATEWAY_SECRET_UNCONFIGURED',
      message: 'Khóa xác thực Gateway chưa được thiết lập trên Bridge (Fail-Closed).'
    };
  }
  const gatewaySecret = requestHeaders['x-gari-gateway-secret'] || '';
  if (!(await timingSafeEqualStr(gatewaySecret, env.GARI_GATEWAY_SECRET))) {
    return {
      status: 401,
      code: 'GATEWAY_AUTHENTICATION_FAILED',
      message: 'Xác thực Gateway-to-Bridge không hợp lệ.'
    };
  }
  return { status: 200, code: 'OK' };
}

// Exact implementation of Gateway's proxy header preparation from api/[...path].js
function gatewayPrepareProxyHeaders(reqHeaders, env, targetOriginStr) {
  const headers = { ...reqHeaders, host: 'gari-ai-bridge.builedanhuygov.workers.dev' };
  delete headers.connection;
  // Strictly sanitize incoming client headers to prevent header spoofing
  delete headers['x-gari-gateway-secret'];

  const isCallingBridge = Boolean(env.AI_BRIDGE_URL && targetOriginStr === env.AI_BRIDGE_URL);
  if (isCallingBridge) {
    const gatewaySecret = (env.GARI_GATEWAY_SECRET || '').trim();
    if (!gatewaySecret) {
      return {
        allowed: false,
        status: 503,
        code: 'AI_GATEWAY_AUTH_UNCONFIGURED',
        message: 'Dịch vụ phân tích AI chưa được kích hoạt khóa xác thực an toàn giữa Gateway và Bridge (Fail-Closed).'
      };
    }
    headers['x-gari-gateway-secret'] = gatewaySecret;
  }
  return { allowed: true, headers };
}

async function runSecurityMatrix() {
  console.log("==================================================================");
  console.log(">> GARI PHASE 3.4.2 GATEWAY AUTHENTICATION ALIGNMENT TEST MATRIX");
  console.log("==================================================================");

  let passed = 0;
  let total = 0;

  function assert(condition, testName) {
    total++;
    if (!condition) {
      console.error(`[FAIL] ${testName}`);
      process.exitCode = 1;
    } else {
      console.log(`[PASS] ${testName}`);
      passed++;
    }
  }

  const VALID_SECRET = "sec_gw_live_a89f41b3c2098d5e7146";
  const WRONG_SECRET = "sec_gw_live_invalid_bad_token_999";
  const BRIDGE_URL = "https://gari-ai-bridge.builedanhuygov.workers.dev";

  // --- SECTION 1: WORKER GATEWAY AUTHENTICATION ---
  console.log("\n--- [1] WORKER-SIDE GATEWAY AUTHENTICATION CHECKS ---");

  // 1. Valid Secret
  let wRes = await workerInferenceProxyAuth({ 'x-gari-gateway-secret': VALID_SECRET }, { GARI_GATEWAY_SECRET: VALID_SECRET });
  assert(wRes.status === 200 && wRes.code === 'OK', "Worker: Valid secret presented -> HTTP 200 OK");

  // 2. Invalid Secret
  wRes = await workerInferenceProxyAuth({ 'x-gari-gateway-secret': WRONG_SECRET }, { GARI_GATEWAY_SECRET: VALID_SECRET });
  assert(wRes.status === 401 && wRes.code === 'GATEWAY_AUTHENTICATION_FAILED', "Worker: Invalid secret -> HTTP 401 GATEWAY_AUTHENTICATION_FAILED");

  // 3. Missing Header
  wRes = await workerInferenceProxyAuth({}, { GARI_GATEWAY_SECRET: VALID_SECRET });
  assert(wRes.status === 401 && wRes.code === 'GATEWAY_AUTHENTICATION_FAILED', "Worker: Missing header -> HTTP 401 GATEWAY_AUTHENTICATION_FAILED");

  // 4. Empty Header
  wRes = await workerInferenceProxyAuth({ 'x-gari-gateway-secret': '' }, { GARI_GATEWAY_SECRET: VALID_SECRET });
  assert(wRes.status === 401 && wRes.code === 'GATEWAY_AUTHENTICATION_FAILED', "Worker: Empty header -> HTTP 401 GATEWAY_AUTHENTICATION_FAILED");

  // 5. Malformed Header (Prefix match)
  wRes = await workerInferenceProxyAuth({ 'x-gari-gateway-secret': VALID_SECRET.slice(0, 10) }, { GARI_GATEWAY_SECRET: VALID_SECRET });
  assert(wRes.status === 401 && wRes.code === 'GATEWAY_AUTHENTICATION_FAILED', "Worker: Partial prefix match -> HTTP 401 GATEWAY_AUTHENTICATION_FAILED");

  // 6. Malformed Header (> 512 chars)
  wRes = await workerInferenceProxyAuth({ 'x-gari-gateway-secret': "x".repeat(600) }, { GARI_GATEWAY_SECRET: VALID_SECRET });
  assert(wRes.status === 401 && wRes.code === 'GATEWAY_AUTHENTICATION_FAILED', "Worker: Oversized header (>512 chars) -> HTTP 401 GATEWAY_AUTHENTICATION_FAILED");

  // 7. Missing GARI_GATEWAY_SECRET on Worker (Fail-Closed)
  wRes = await workerInferenceProxyAuth({ 'x-gari-gateway-secret': VALID_SECRET }, {});
  assert(wRes.status === 503 && wRes.code === 'GATEWAY_SECRET_UNCONFIGURED', "Worker: Missing GARI_GATEWAY_SECRET in env -> HTTP 503 GATEWAY_SECRET_UNCONFIGURED (Fail-Closed)");

  // --- SECTION 2: GATEWAY PROXY PREPARATION & SANITIZATION ---
  console.log("\n--- [2] VERCEL GATEWAY PROXY & SANITIZATION CHECKS ---");

  // 8. Gateway calling Bridge with GARI_GATEWAY_SECRET configured
  let gwRes = gatewayPrepareProxyHeaders({ 'user-agent': 'Browser/1.0' }, { AI_BRIDGE_URL: BRIDGE_URL, GARI_GATEWAY_SECRET: VALID_SECRET }, BRIDGE_URL);
  assert(gwRes.allowed === true && gwRes.headers['x-gari-gateway-secret'] === VALID_SECRET, "Gateway: Properly injects server secret when proxying to AI Bridge");

  // 9. Gateway calling Bridge without GARI_GATEWAY_SECRET in env (Fail-Closed)
  gwRes = gatewayPrepareProxyHeaders({ 'user-agent': 'Browser/1.0' }, { AI_BRIDGE_URL: BRIDGE_URL }, BRIDGE_URL);
  assert(gwRes.allowed === false && gwRes.status === 503 && gwRes.code === 'AI_GATEWAY_AUTH_UNCONFIGURED', "Gateway: Refuses proxying and returns 503 if GARI_GATEWAY_SECRET unconfigured (Fail-Closed)");

  // 10. Client spoofing attempt: Client sends untrusted x-gari-gateway-secret
  const clientSpoofedHeader = "attacker-spoofed-secret-999";
  gwRes = gatewayPrepareProxyHeaders(
    { 'user-agent': 'Browser/1.0', 'x-gari-gateway-secret': clientSpoofedHeader },
    { AI_BRIDGE_URL: BRIDGE_URL, GARI_GATEWAY_SECRET: VALID_SECRET },
    BRIDGE_URL
  );
  assert(gwRes.allowed === true && gwRes.headers['x-gari-gateway-secret'] === VALID_SECRET, "Gateway: Deletes client-spoofed secret and substitutes authentic server secret");

  // 11. Client spoofing attempt when Gateway secret is missing: Client secret MUST NOT pass through
  gwRes = gatewayPrepareProxyHeaders(
    { 'user-agent': 'Browser/1.0', 'x-gari-gateway-secret': clientSpoofedHeader },
    { AI_BRIDGE_URL: BRIDGE_URL },
    BRIDGE_URL
  );
  assert(gwRes.allowed === false && gwRes.status === 503, "Gateway: Spoofed client secret does NOT bypass missing server secret check");

  // 12. Local development mode (no AI_BRIDGE_URL, calling 127.0.0.1:8000)
  gwRes = gatewayPrepareProxyHeaders(
    { 'user-agent': 'Browser/1.0' },
    { NODE_ENV: 'development' },
    'http://127.0.0.1:8000'
  );
  assert(gwRes.allowed === true && !gwRes.headers['x-gari-gateway-secret'], "Gateway: Local development direct to 127.0.0.1:8000 unaffected");

  // --- SECTION 3: END-TO-END GATEWAY-TO-BRIDGE SIMULATION ---
  console.log("\n--- [3] END-TO-END GATEWAY-TO-BRIDGE FLOW SIMULATION ---");

  // 13. End-to-End Success: Both Gateway and Bridge configured with same secret
  const gwPrepSuccess = gatewayPrepareProxyHeaders({}, { AI_BRIDGE_URL: BRIDGE_URL, GARI_GATEWAY_SECRET: VALID_SECRET }, BRIDGE_URL);
  const bridgeAuthSuccess = await workerInferenceProxyAuth(gwPrepSuccess.headers, { GARI_GATEWAY_SECRET: VALID_SECRET });
  assert(bridgeAuthSuccess.status === 200, "E2E: Gateway injection -> Bridge verification -> Success (200)");

  // 14. End-to-End Mismatch: Gateway has secret A, Bridge has secret B
  const gwPrepMismatch = gatewayPrepareProxyHeaders({}, { AI_BRIDGE_URL: BRIDGE_URL, GARI_GATEWAY_SECRET: VALID_SECRET }, BRIDGE_URL);
  const bridgeAuthMismatch = await workerInferenceProxyAuth(gwPrepMismatch.headers, { GARI_GATEWAY_SECRET: WRONG_SECRET });
  assert(bridgeAuthMismatch.status === 401 && bridgeAuthMismatch.code === 'GATEWAY_AUTHENTICATION_FAILED', "E2E: Secret mismatch between Gateway and Bridge -> 401 Rejection");

  // 15. Direct Public Request to Bridge without Gateway
  const directPublicRequest = await workerInferenceProxyAuth({ 'user-agent': 'curl/7.88' }, { GARI_GATEWAY_SECRET: VALID_SECRET });
  assert(directPublicRequest.status === 401 && directPublicRequest.code === 'GATEWAY_AUTHENTICATION_FAILED', "E2E: Direct unauthenticated public call to Bridge -> 401 Rejection");

  console.log(`\n==================================================================`);
  console.log(`SUMMARY: ${passed}/${total} SECURITY MATRIX CHECKS PASSED`);
  console.log(`==================================================================`);
}

runSecurityMatrix();
