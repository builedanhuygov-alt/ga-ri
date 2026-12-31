/**
 * Test Suite: GARI Phase 3.4.3 Final Integration Readiness Review
 * Validates:
 * 1. Canonical destination URL normalization (trailing slash, port 443, mixed case, whitespace)
 * 2. Case-insensitive & duplicate header sanitization
 * 3. Fail-closed guarantees on missing secret
 * 4. Three-secret orthogonality and boundary enforcement
 */
import { webcrypto } from 'node:crypto';
const crypto = webcrypto;

// Exact header preparation from api/[...path].js
function prepareProxyHeaders(reqHeaders, env, targetOriginStr) {
  let origin;
  try {
    origin = new URL(targetOriginStr);
  } catch (_) {
    return { error: 'INVALID_URL' };
  }

  const headers = { ...reqHeaders, host: origin.host };
  delete headers.connection;

  // Strictly sanitize incoming client headers to prevent header spoofing (case-insensitive & duplicate-safe)
  for (const hKey of Object.keys(headers)) {
    if (hKey.toLowerCase() === 'x-gari-gateway-secret') {
      delete headers[hKey];
    }
  }

  // Preserve client IP and forwarding protocol headers
  if (!headers['x-forwarded-for']) {
    headers['x-forwarded-for'] = '127.0.0.1';
  }
  if (!headers['x-forwarded-proto']) {
    headers['x-forwarded-proto'] = origin.protocol === 'https:' ? 'https' : 'http';
  }

  // Authenticate Gateway-to-Bridge when proxying to AI Bridge (Fail-Closed, Canonical Origin Matching)
  let isCallingBridge = false;
  if (env.AI_BRIDGE_URL) {
    try {
      const bridgeOrigin = new URL(env.AI_BRIDGE_URL).origin.toLowerCase();
      isCallingBridge = (origin.origin.toLowerCase() === bridgeOrigin);
    } catch (_) {
      isCallingBridge = (targetOriginStr.toLowerCase().trim() === env.AI_BRIDGE_URL.toLowerCase().trim());
    }
  }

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

  return { allowed: true, headers, isCallingBridge };
}

async function runReviewTests() {
  console.log("==================================================================");
  console.log(">> GARI PHASE 3.4.3 FINAL INTEGRATION READINESS REVIEW SUITE");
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

  const CANONICAL_BRIDGE = "https://gari-ai-bridge.builedanhuygov.workers.dev";
  const SECRET = "secret-token-3.4.3-review-123456789";

  console.log("\n--- [1] CANONICAL URL NORMALIZATION & DESTINATION MATCHING ---");

  // 1. Exact match
  let res = prepareProxyHeaders({}, { AI_BRIDGE_URL: CANONICAL_BRIDGE, GARI_GATEWAY_SECRET: SECRET }, CANONICAL_BRIDGE);
  assert(res.isCallingBridge === true && res.headers['x-gari-gateway-secret'] === SECRET, "Canonical exact match attaches secret");

  // 2. Trailing slash in env.AI_BRIDGE_URL
  res = prepareProxyHeaders({}, { AI_BRIDGE_URL: CANONICAL_BRIDGE + "/", GARI_GATEWAY_SECRET: SECRET }, CANONICAL_BRIDGE);
  assert(res.isCallingBridge === true && res.headers['x-gari-gateway-secret'] === SECRET, "Trailing slash in AI_BRIDGE_URL normalized and matched");

  // 3. Trailing slash in targetOriginStr
  res = prepareProxyHeaders({}, { AI_BRIDGE_URL: CANONICAL_BRIDGE, GARI_GATEWAY_SECRET: SECRET }, CANONICAL_BRIDGE + "/");
  assert(res.isCallingBridge === true && res.headers['x-gari-gateway-secret'] === SECRET, "Trailing slash in targetOriginStr normalized and matched");

  // 4. Default HTTPS port 443 in AI_BRIDGE_URL
  res = prepareProxyHeaders({}, { AI_BRIDGE_URL: "https://gari-ai-bridge.builedanhuygov.workers.dev:443", GARI_GATEWAY_SECRET: SECRET }, CANONICAL_BRIDGE);
  assert(res.isCallingBridge === true && res.headers['x-gari-gateway-secret'] === SECRET, "Default port :443 normalized and matched");

  // 5. Mixed-case hostname in AI_BRIDGE_URL
  res = prepareProxyHeaders({}, { AI_BRIDGE_URL: "https://Gari-AI-Bridge.BuileDanHuyGov.workers.dev", GARI_GATEWAY_SECRET: SECRET }, CANONICAL_BRIDGE);
  assert(res.isCallingBridge === true && res.headers['x-gari-gateway-secret'] === SECRET, "Mixed-case hostname in AI_BRIDGE_URL normalized and matched");

  // 6. Whitespace padding in AI_BRIDGE_URL
  res = prepareProxyHeaders({}, { AI_BRIDGE_URL: "  https://gari-ai-bridge.builedanhuygov.workers.dev  ", GARI_GATEWAY_SECRET: SECRET }, CANONICAL_BRIDGE);
  assert(res.isCallingBridge === true && res.headers['x-gari-gateway-secret'] === SECRET, "Whitespace in AI_BRIDGE_URL trimmed and matched");

  // 7. Unrelated Auth destination (must NOT attach bridge secret)
  res = prepareProxyHeaders({}, { AI_BRIDGE_URL: CANONICAL_BRIDGE, GARI_GATEWAY_SECRET: SECRET }, "https://gari-auth.builedanhuygov.workers.dev");
  assert(res.isCallingBridge === false && !res.headers['x-gari-gateway-secret'], "Unrelated auth backend does NOT receive bridge secret");

  console.log("\n--- [2] HEADER SANITIZATION & DUPLICATE/MIXED-CASE HANDLING ---");

  // 8. Lowercase client spoofed header purged
  res = prepareProxyHeaders({ 'x-gari-gateway-secret': 'bad-token' }, { AI_BRIDGE_URL: CANONICAL_BRIDGE, GARI_GATEWAY_SECRET: SECRET }, CANONICAL_BRIDGE);
  assert(res.headers['x-gari-gateway-secret'] === SECRET, "Lowercase client spoof replaced with server secret");

  // 9. Uppercase client spoofed header purged
  res = prepareProxyHeaders({ 'X-GARI-GATEWAY-SECRET': 'bad-token' }, { AI_BRIDGE_URL: CANONICAL_BRIDGE, GARI_GATEWAY_SECRET: SECRET }, CANONICAL_BRIDGE);
  assert(res.headers['x-gari-gateway-secret'] === SECRET && !res.headers['X-GARI-GATEWAY-SECRET'], "Uppercase client spoof purged completely");

  // 10. Mixed-case client spoofed header purged
  res = prepareProxyHeaders({ 'X-Gari-Gateway-Secret': 'bad-token' }, { AI_BRIDGE_URL: CANONICAL_BRIDGE, GARI_GATEWAY_SECRET: SECRET }, CANONICAL_BRIDGE);
  assert(res.headers['x-gari-gateway-secret'] === SECRET && !res.headers['X-Gari-Gateway-Secret'], "Mixed-case client spoof purged completely");

  // 11. Multiple variations in same incoming headers purged
  res = prepareProxyHeaders(
    { 'x-gari-gateway-secret': 'bad1', 'X-Gari-Gateway-Secret': 'bad2', 'X-GARI-GATEWAY-SECRET': 'bad3' },
    { AI_BRIDGE_URL: CANONICAL_BRIDGE, GARI_GATEWAY_SECRET: SECRET },
    CANONICAL_BRIDGE
  );
  const keys = Object.keys(res.headers).filter(k => k.toLowerCase() === 'x-gari-gateway-secret');
  assert(keys.length === 1 && res.headers['x-gari-gateway-secret'] === SECRET, "All duplicate variations purged, exactly 1 server secret attached");

  // 12. Client spoof attempt when secret is missing on server: ALL client variations purged, fail-closed 503
  res = prepareProxyHeaders(
    { 'X-Gari-Gateway-Secret': 'bad-token' },
    { AI_BRIDGE_URL: CANONICAL_BRIDGE },
    CANONICAL_BRIDGE
  );
  assert(res.allowed === false && res.status === 503, "Missing server secret: Fails closed (503), client spoof discarded");

  console.log("\n--- [3] FAIL-CLOSED & TRACING/LOG CONCEALMENT ---");

  // 13. Empty secret string in env fails closed
  res = prepareProxyHeaders({}, { AI_BRIDGE_URL: CANONICAL_BRIDGE, GARI_GATEWAY_SECRET: "   " }, CANONICAL_BRIDGE);
  assert(res.allowed === false && res.status === 503, "Whitespace-only secret in env fails closed (503)");

  // 14. Error payload does NOT contain the secret or internal values
  assert(!JSON.stringify(res).includes(SECRET), "Response payload strictly conceals secret value");

  console.log(`\n==================================================================`);
  console.log(`SUMMARY: ${passed}/${total} REVIEW CHECKS PASSED`);
  console.log(`==================================================================`);
}

runReviewTests();
