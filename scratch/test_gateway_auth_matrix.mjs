/**
 * Standalone Unit Test Suite: Gateway Authentication & Timing-Safe Verification
 * Tests the exact implementation from scratch/gari_ai_bridge_worker.js
 */
import { webcrypto } from 'node:crypto';
const crypto = webcrypto;

// Exact functions from scratch/gari_ai_bridge_worker.js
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

// Simulated Gateway Authentication Gate from handleInferenceProxy
async function authenticateGateway(requestHeaders, env) {
  const gatewaySecret = requestHeaders['x-gari-gateway-secret'] || '';
  if (env.GARI_GATEWAY_SECRET && !(await timingSafeEqualStr(gatewaySecret, env.GARI_GATEWAY_SECRET))) {
    return { status: 401, code: 'GATEWAY_AUTHENTICATION_FAILED', allowed: false };
  }
  return { status: 200, code: 'OK', allowed: true };
}

async function runTests() {
  console.log("=== GATEWAY AUTHENTICATION & TIMING-SAFE TEST SUITE ===");
  const configuredSecret = "gari-super-secure-token-1234567890-abcdef";
  const envWithSecret = { GARI_GATEWAY_SECRET: configuredSecret };
  const envWithoutSecret = {};

  let passed = 0;
  let total = 0;

  function assert(condition, message) {
    total++;
    if (!condition) {
      console.error(`[FAIL] ${message}`);
      process.exitCode = 1;
    } else {
      console.log(`[PASS] ${message}`);
      passed++;
    }
  }

  // 1. Correct secret presented
  let res = await authenticateGateway({ 'x-gari-gateway-secret': configuredSecret }, envWithSecret);
  assert(res.allowed === true && res.status === 200, "Correct secret: Successfully allowed (200)");

  // 2. Wrong secret presented
  res = await authenticateGateway({ 'x-gari-gateway-secret': "wrong-secret-token" }, envWithSecret);
  assert(res.allowed === false && res.status === 401 && res.code === 'GATEWAY_AUTHENTICATION_FAILED', "Wrong secret: Rejected (401 GATEWAY_AUTHENTICATION_FAILED)");

  // 3. Missing secret header
  res = await authenticateGateway({}, envWithSecret);
  assert(res.allowed === false && res.status === 401, "Missing header: Rejected (401)");

  // 4. Empty secret header
  res = await authenticateGateway({ 'x-gari-gateway-secret': "" }, envWithSecret);
  assert(res.allowed === false && res.status === 401, "Empty header: Rejected (401)");

  // 5. Spoofed / Prefix / Suffix match
  res = await authenticateGateway({ 'x-gari-gateway-secret': configuredSecret.substring(0, 10) }, envWithSecret);
  assert(res.allowed === false && res.status === 401, "Prefix only: Rejected (401)");

  res = await authenticateGateway({ 'x-gari-gateway-secret': configuredSecret + "-extra" }, envWithSecret);
  assert(res.allowed === false && res.status === 401, "Suffix added: Rejected (401)");

  // 6. Oversized payload (> 512 characters)
  const hugeSecret = "a".repeat(600);
  res = await authenticateGateway({ 'x-gari-gateway-secret': hugeSecret }, envWithSecret);
  assert(res.allowed === false && res.status === 401, "Oversized secret (>512 chars): Rejected (401)");

  // 7. Non-string inputs to timingSafeEqualStr
  assert((await timingSafeEqualStr(null, configuredSecret)) === false, "null comparison rejected");
  assert((await timingSafeEqualStr(undefined, configuredSecret)) === false, "undefined comparison rejected");
  assert((await timingSafeEqualStr(12345, configuredSecret)) === false, "number comparison rejected");
  assert((await timingSafeEqualStr({}, configuredSecret)) === false, "object comparison rejected");

  // 8. Unconfigured environment (env.GARI_GATEWAY_SECRET unset)
  res = await authenticateGateway({}, envWithoutSecret);
  assert(res.allowed === true, "Unconfigured secret: Bypasses check when env.GARI_GATEWAY_SECRET is unset");

  console.log(`\nResults: ${passed}/${total} checks passed.`);
}

runTests();
