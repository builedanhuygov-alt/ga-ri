/**
 * GARI AgriTech AI Lab — Cloudflare Worker Stable Bridge (gari-ai-bridge)
 * Enterprise-grade, Zero-Cost, Hardened Edge Reverse Proxy
 * Subdomain: builedanhuygov.workers.dev
 * Endpoint: https://gari-ai-bridge.builedanhuygov.workers.dev
 *
 * Architecture:
 * Vercel Gateway -> Cloudflare Worker (Static Hostname) -> Cloudflare Quick Tunnel -> Local AI Worker
 */

// In-memory runtime cache to minimize KV read operations
let cachedUpstream = null;
let cacheExpiry = 0;
let circuitBreaker = { failures: 0, lastFailure: 0, state: 'CLOSED' };

const MAX_PAYLOAD_SIZE = 10 * 1024 * 1024; // 10MB
const GATEWAY_TIMEOUT_MS = 45000;          // 45 seconds
const CIRCUIT_THRESHOLD = 3;               // 3 consecutive failures
const CIRCUIT_COOLDOWN_MS = 15000;         // 15 seconds cool-down

/**
 * Constant-time string equality comparison using Web Crypto SHA-256 Digest
 * Digests both inputs to 32 bytes before comparison, preventing:
 * 1. TypeError on mismatched buffer lengths in crypto.subtle.timingSafeEqual.
 * 2. Timing side-channels on secret length.
 * 3. Enforces <= 512 chars length bound to prevent hash complexity exhaustion.
 */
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
    // Cross-runtime constant-time XOR fallback on fixed 32-byte SHA-256 digests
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

/**
 * Constant-time HMAC-SHA256 signature verification via Web Crypto API
 */
async function verifyHmacSignature(secret, dataString, signatureHex) {
  if (!secret || !dataString || !signatureHex || typeof signatureHex !== 'string') return false;
  if (signatureHex.length !== 64) return false;
  try {
    const encoder = new TextEncoder();
    const key = await crypto.subtle.importKey(
      'raw',
      encoder.encode(secret),
      { name: 'HMAC', hash: 'SHA-256' },
      false,
      ['verify']
    );
    const sigBytes = new Uint8Array(32);
    for (let i = 0; i < 32; i++) {
      sigBytes[i] = parseInt(signatureHex.substr(i * 2, 2), 16);
    }
    return await crypto.subtle.verify('HMAC', key, sigBytes, encoder.encode(dataString));
  } catch (_) {
    return false;
  }
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const requestId = request.headers.get('X-Request-Id') || crypto.randomUUID();

    // CORS preflight
    if (request.method === 'OPTIONS') {
      return new Response(null, {
        status: 204,
        headers: {
          'Access-Control-Allow-Origin': '*',
          'Access-Control-Allow-Methods': 'GET, POST, PUT, PATCH, DELETE, OPTIONS',
          'Access-Control-Allow-Headers': 'Content-Type, Authorization, X-Gari-Gateway-Secret, X-Gari-Worker-Key, X-Request-Id',
          'Access-Control-Max-Age': '86400',
        },
      });
    }

    // 1. ROUTE: /internal/register (Secure Tunnel Registration)
    if (url.pathname === '/internal/register' && request.method === 'POST') {
      return handleRegister(request, env, requestId);
    }

    // 2. ROUTE: /internal/status (Bridge Diagnostics & Circuit Breaker State)
    if (url.pathname === '/internal/status' && request.method === 'GET') {
      return handleStatus(request, env, requestId);
    }

    // 3. ROUTE: /api/health (Public Edge Health Check)
    if (url.pathname === '/api/health' || url.pathname === '/health') {
      return handleHealth(request, env, requestId);
    }

    // 4. ROUTE: Inference & Application APIs (/api/plant/diagnose, /api/predict, etc.)
    if (url.pathname.startsWith('/api/')) {
      return handleInferenceProxy(request, env, url, requestId);
    }

    return jsonResponse(404, 'NOT_FOUND', 'Đường dẫn không tồn tại trên GARI Bridge.', { request_id: requestId });
  },
};

/**
 * Handle Registration of New Quick Tunnel URL with Strict SSRF & Replay Guards
 */
async function handleRegister(request, env, requestId) {
  // A. Authenticate Registration Request (Constant-time comparison)
  const authHeader = request.headers.get('Authorization') || '';
  const expectedSecret = env.GARI_TUNNEL_REGISTER_TOKEN;
  if (!expectedSecret || !(await timingSafeEqualStr(authHeader, `Bearer ${expectedSecret}`))) {
    return jsonResponse(401, 'INVALID_REGISTRATION_CREDENTIALS', 'Xác thực đăng ký tunnel không hợp lệ.', { request_id: requestId });
  }

  // B. Parse JSON Body
  let body;
  try {
    body = await request.json();
  } catch (_) {
    return jsonResponse(400, 'INVALID_JSON_BODY', 'Payload đăng ký không đúng định dạng JSON.', { request_id: requestId });
  }

  const { url: tunnelUrl, timestamp_ms, nonce, generation, signature } = body;

  // C. Anti-Replay Protection: Timestamp check (within ±60s)
  const now = Date.now();
  if (!timestamp_ms || typeof timestamp_ms !== 'number' || Math.abs(now - timestamp_ms) > 60000) {
    return jsonResponse(400, 'REGISTRATION_TIMESTAMP_EXPIRED', 'Thời gian đăng ký vượt quá ngưỡng cho phép (±60s).', { request_id: requestId });
  }

  // C2. Cryptographic HMAC Signature Verification (Binds URL, Timestamp, Nonce)
  const signPayload = `${timestamp_ms}.${nonce}.${tunnelUrl}`;
  const isSigValid = await verifyHmacSignature(expectedSecret, signPayload, signature);
  if (!isSigValid) {
    return jsonResponse(401, 'INVALID_SIGNATURE', 'Chữ ký số HMAC đăng ký không hợp lệ hoặc dữ liệu bị thay đổi.', { request_id: requestId });
  }

  // D1. Bound Generation to Timestamp to Prevent Massive Generation Spoofing
  const incomingGen = Number(generation);
  if (isNaN(incomingGen) || incomingGen !== timestamp_ms) {
    return jsonResponse(400, 'INVALID_GENERATION', 'Generation bắt buộc phải trùng khớp với timestamp_ms đã ký số.', { request_id: requestId });
  }

  // Nonce format validation
  if (!nonce || typeof nonce !== 'string' || nonce.length < 16) {
    return jsonResponse(400, 'INVALID_NONCE', 'Nonce không hợp lệ hoặc độ dài không đủ an toàn.', { request_id: requestId });
  }

  // Fail-Closed: D1 Database is the EXCLUSIVE authoritative engine for registration
  if (!env.GARI_BRIDGE_D1) {
    return jsonResponse(503, 'D1_STORAGE_REQUIRED', 'Cloudflare D1 bắt buộc để đảm bảo an toàn giao dịch đăng ký (Fail-Closed). Đăng ký bị từ chối khi thiếu D1.', { request_id: requestId });
  }

  // E. Strict SSRF Protection: Validate Hostname, Scheme, Userinfo, Port & Path
  let parsedUrl;
  try {
    parsedUrl = new URL(tunnelUrl);
  } catch (_) {
    return jsonResponse(400, 'MALFORMED_URL', 'URL tunnel không hợp lệ.', { request_id: requestId });
  }

  if (parsedUrl.protocol !== 'https:') {
    return jsonResponse(400, 'HTTPS_REQUIRED', 'Tunnel bắt buộc sử dụng giao thức HTTPS.', { request_id: requestId });
  }

  if (parsedUrl.username || parsedUrl.password) {
    return jsonResponse(400, 'USERINFO_FORBIDDEN', 'Thông tin xác thực userinfo trong URL không được phép.', { request_id: requestId });
  }

  if (parsedUrl.search || parsedUrl.hash) {
    return jsonResponse(400, 'QUERY_HASH_FORBIDDEN', 'Tham số truy vấn hoặc hash không được phép trong URL tunnel.', { request_id: requestId });
  }

  // Allow ONLY *.trycloudflare.com suffix
  const hostname = parsedUrl.hostname.toLowerCase();
  const tryCloudflareRegex = /^[a-z0-9][a-z0-9-]{2,62}\.trycloudflare\.com$/;
  if (!tryCloudflareRegex.test(hostname)) {
    return jsonResponse(403, 'FORBIDDEN_HOSTNAME', 'Hostname không thuộc định dạng Quick Tunnel cho phép (*.trycloudflare.com).', {
      hostname,
      request_id: requestId
    });
  }

  // Strict anti-IP and anti-port check
  if (parsedUrl.port && parsedUrl.port !== '443') {
    return jsonResponse(400, 'INVALID_PORT', 'Cổng tùy chỉnh không được phép. Chỉ chấp nhận cổng mặc định 443.', { request_id: requestId });
  }
  if (parsedUrl.pathname !== '/' && parsedUrl.pathname !== '') {
    return jsonResponse(400, 'INVALID_PATH', 'Đường dẫn tunnel đăng ký phải là root (/).', { request_id: requestId });
  }

  // F. Active Upstream Verification: Probe new tunnel before committing to KV
  try {
    const probeRes = await fetch(`${parsedUrl.origin}/api/health`, {
      method: 'GET',
      headers: {
        'User-Agent': 'GARI-Bridge-HealthProbe/1.0',
        'X-Gari-Worker-Key': env.GARI_WORKER_SECRET_KEY || '',
      },
      redirect: 'manual', // Prevent SSRF via 3xx redirects to internal/cloud metadata
      signal: AbortSignal.timeout(8000),
    });

    if (probeRes.status >= 300 && probeRes.status < 400) {
      return jsonResponse(502, 'TUNNEL_REDIRECT_FORBIDDEN', 'Tunnel không được phép chuyển hướng (3xx Redirect bị từ chối).', { request_id: requestId });
    }

    if (!probeRes.ok) {
      return jsonResponse(502, 'TUNNEL_PROBE_FAILED', `Kiểm tra tunnel mới không đạt phản hồi hợp lệ (HTTP ${probeRes.status}).`, { request_id: requestId });
    }
  } catch (err) {
    return jsonResponse(502, 'TUNNEL_UNREACHABLE', `Không thể kết nối đến tunnel vừa cung cấp: ${err.message}`, { request_id: requestId });
  }

  // G. Atomic Persistence: Cloudflare D1 (Sole Authority Engine — Fail-Closed)
  try {
    // 1. Full-Identity Idempotent Retry Check (Case J)
    // Matches exact origin, exact generation, AND exact active_nonce
    const activeRow = await env.GARI_BRIDGE_D1.prepare(
      "SELECT origin, generation, active_nonce FROM tunnel_state WHERE id = 'active'"
    ).first();

    if (activeRow && activeRow.origin === parsedUrl.origin && activeRow.generation === incomingGen && activeRow.active_nonce === nonce) {
      return jsonResponse(200, 'REGISTRATION_IDEMPOTENT_CONFIRMED', 'Đăng ký trùng khớp hoàn toàn danh tính trạng thái hiện tại (Idempotent retry).', {
        storage_engine: 'D1_ATOMIC',
        origin: activeRow.origin,
        generation: activeRow.generation,
        request_id: requestId
      });
    }

    // 2. Pre-Check Stale Generation (Case C)
    if (activeRow && incomingGen <= activeRow.generation) {
      return jsonResponse(409, 'STALE_GENERATION', 'Thế hệ đăng ký cũ hơn hoặc bằng cấu hình hiện tại.', {
        incoming_generation: incomingGen,
        current_generation: activeRow.generation,
        request_id: requestId
      });
    }

    // 3. Atomic Batch Transaction (Guaranteed atomicity via D1 env.DB.batch)
    // Statements:
    // Stmt 0: Prune nonces older than 120s (safe because timestamp check enforces ±60s)
    // Stmt 1: Insert nonce into used_nonces (PRIMARY KEY constraint aborts batch if duplicate)
    // Stmt 2: Upsert tunnel_state (Trigger aborts batch if generation <= existing)
    const registeredAt = new Date().toISOString();
    const batchResults = await env.GARI_BRIDGE_D1.batch([
      env.GARI_BRIDGE_D1.prepare("DELETE FROM used_nonces WHERE timestamp_ms < ?").bind(now - 120000),
      env.GARI_BRIDGE_D1.prepare("INSERT INTO used_nonces (nonce, timestamp_ms, created_at) VALUES (?, ?, ?)").bind(nonce, timestamp_ms, now),
      env.GARI_BRIDGE_D1.prepare(`
        INSERT INTO tunnel_state (id, origin, generation, active_nonce, registered_at, updated_at)
        VALUES ('active', ?1, ?2, ?3, ?4, ?5)
        ON CONFLICT(id) DO UPDATE SET
          origin = excluded.origin,
          generation = excluded.generation,
          active_nonce = excluded.active_nonce,
          registered_at = excluded.registered_at,
          updated_at = excluded.updated_at;
      `).bind(parsedUrl.origin, incomingGen, nonce, registeredAt, now)
    ]);

    // 4. Verify batch results explicitly
    const stateChanges = batchResults[2]?.meta?.changes ?? batchResults[2]?.changes ?? 0;
    if (stateChanges === 0) {
      return jsonResponse(409, 'STALE_GENERATION', 'Cập nhật tunnel thất bại do thế hệ đăng ký bị cạnh tranh hoặc cũ hơn.', { request_id: requestId });
    }

    // Update in-memory isolate cache
    cachedUpstream = parsedUrl.origin;
    cacheExpiry = now + 30000;
    circuitBreaker = { failures: 0, lastFailure: 0, state: 'CLOSED' };

    // Asynchronously mirror to KV read-cache (optional, non-authoritative)
    if (env.GARI_BRIDGE_KV) {
      try {
        await env.GARI_BRIDGE_KV.put('TUNNEL_UPSTREAM_CONFIG', JSON.stringify({
          origin: parsedUrl.origin,
          generation: incomingGen,
          registered_at: registeredAt,
          status: 'ACTIVE'
        }), { expirationTtl: 300 });
      } catch (_) {}
    }

    return jsonResponse(200, 'REGISTRATION_SUCCESS', 'Đăng ký tunnel thành công qua D1 Transaction.', {
      storage_engine: 'D1_ATOMIC',
      origin: parsedUrl.origin,
      generation: incomingGen,
      registered_at: registeredAt,
      request_id: requestId
    });

  } catch (d1Err) {
    if (d1Err.message?.includes('STALE_GENERATION')) {
      return jsonResponse(409, 'STALE_GENERATION', 'Thế hệ đăng ký cũ hơn hoặc bằng cấu hình hiện tại (Trigger ABORT).', { request_id: requestId });
    }
    if (d1Err.message?.includes('UNIQUE') || d1Err.message?.includes('PRIMARYKEY') || d1Err.message?.includes('constraint')) {
      return jsonResponse(409, 'REPLAY_ATTACK_DETECTED', 'Phát hiện yêu cầu đăng ký lặp lại (Nonce đã tồn tại trong D1).', { request_id: requestId });
    }
    return jsonResponse(503, 'DATABASE_TRANSACTION_FAILED', `Lỗi giao dịch D1: ${d1Err.message}`, { request_id: requestId });
  }
}

/**
 * Handle Inference Proxy to Upstream Local Worker
 */
async function handleInferenceProxy(request, env, url, requestId) {
  // A. Authenticate Gateway-to-Bridge (Constant-time comparison — Strictly Mandatory)
  if (!env.GARI_GATEWAY_SECRET) {
    return jsonResponse(503, 'GATEWAY_SECRET_UNCONFIGURED', 'Khóa xác thực Gateway chưa được thiết lập trên Bridge (Fail-Closed).', { request_id: requestId });
  }
  const gatewaySecret = request.headers.get('X-Gari-Gateway-Secret') || '';
  if (!(await timingSafeEqualStr(gatewaySecret, env.GARI_GATEWAY_SECRET))) {
    return jsonResponse(401, 'GATEWAY_AUTHENTICATION_FAILED', 'Xác thực Gateway-to-Bridge không hợp lệ.', { request_id: requestId });
  }

  // B. Enforce Request Size Limit
  const contentLength = Number(request.headers.get('Content-Length')) || 0;
  if (contentLength > MAX_PAYLOAD_SIZE) {
    return jsonResponse(413, 'PAYLOAD_TOO_LARGE', 'Kích thước dữ liệu vượt quá giới hạn 10MB.', { request_id: requestId });
  }

  // C. Check Circuit Breaker
  const now = Date.now();
  if (circuitBreaker.state === 'OPEN') {
    if (now - circuitBreaker.lastFailure < CIRCUIT_COOLDOWN_MS) {
      return jsonResponse(503, 'CIRCUIT_BREAKER_OPEN', 'Hệ thống chẩn đoán đang tự cách ly do mất kết nối máy chủ AI cục bộ. Vui lòng thử lại sau 15 giây.', { request_id: requestId });
    }
    // Half-open attempt
    circuitBreaker.state = 'HALF_OPEN';
  }

  // D. Resolve Active Upstream Origin
  const upstreamOrigin = await getUpstreamOrigin(env);
  if (!upstreamOrigin) {
    return jsonResponse(503, 'TUNNEL_NOT_CONFIGURED', 'Chưa có đường hầm AI Worker nào được đăng ký.', { request_id: requestId });
  }

  // E. Construct Upstream Request
  const targetUrl = new URL(url.pathname + url.search, upstreamOrigin);
  const upstreamHeaders = new Headers(request.headers);
  upstreamHeaders.set('Host', new URL(upstreamOrigin).hostname);
  upstreamHeaders.set('X-Request-Id', requestId);
  upstreamHeaders.set('X-Gari-Worker-Key', env.GARI_WORKER_SECRET_KEY || '');
  upstreamHeaders.delete('X-Gari-Gateway-Secret'); // Do not leak Gateway secret to worker

  try {
    const upstreamRes = await fetch(targetUrl.toString(), {
      method: request.method,
      headers: upstreamHeaders,
      body: ['GET', 'HEAD'].includes(request.method) ? null : request.body,
      redirect: 'manual', // Prevent SSRF redirect exploitation
      signal: AbortSignal.timeout(GATEWAY_TIMEOUT_MS),
    });

    // Reset circuit breaker on success
    if (circuitBreaker.state !== 'CLOSED') {
      circuitBreaker = { failures: 0, lastFailure: 0, state: 'CLOSED' };
    }

    // Stream response back preserving content-type, status, and request-id
    const responseHeaders = new Headers(upstreamRes.headers);
    responseHeaders.set('X-Request-Id', requestId);
    responseHeaders.set('Access-Control-Allow-Origin', '*');

    return new Response(upstreamRes.body, {
      status: upstreamRes.status,
      statusText: upstreamRes.statusText,
      headers: responseHeaders,
    });

  } catch (err) {
    recordFailure();

    if (err.name === 'TimeoutError' || err.message?.includes('timeout')) {
      return jsonResponse(504, 'GATEWAY_TIMEOUT', 'Xử lý suy luận trên máy chủ AI vượt quá thời gian quy định (45s).', { request_id: requestId });
    }

    return jsonResponse(503, 'WORKER_OFFLINE', 'Không thể kết nối đến máy chủ AI Worker cục bộ qua đường hầm Cloudflare.', {
      detail: err.message,
      request_id: requestId
    });
  }
}

/**
 * Handle Public Bridge Health Check
 */
async function handleHealth(request, env, requestId) {
  const upstreamOrigin = await getUpstreamOrigin(env);
  let upstreamHealth = 'unreachable';

  if (upstreamOrigin) {
    try {
      const res = await fetch(`${upstreamOrigin}/api/health`, {
        method: 'GET',
        headers: { 'X-Gari-Worker-Key': env.GARI_WORKER_SECRET_KEY || '' },
        signal: AbortSignal.timeout(3000),
      });
      if (res.ok) upstreamHealth = 'healthy';
    } catch (_) {}
  }

  return jsonResponse(200, 'HEALTH_OK', 'GARI Cloudflare Worker Stable Bridge hoạt động bình thường.', {
    service: 'GARI AI Bridge',
    environment: 'production',
    bridge_domain: 'builedanhuygov.workers.dev',
    upstream_status: upstreamHealth,
    has_upstream: Boolean(upstreamOrigin),
    circuit_breaker: circuitBreaker.state,
    request_id: requestId,
  });
}

/**
 * Handle Diagnostics
 */
async function handleStatus(request, env, requestId) {
  const auth = request.headers.get('Authorization') || '';
  if (!env.GARI_TUNNEL_REGISTER_TOKEN || !(await timingSafeEqualStr(auth, `Bearer ${env.GARI_TUNNEL_REGISTER_TOKEN}`))) {
    return jsonResponse(401, 'UNAUTHORIZED', 'Truy cập yêu cầu quyền quản trị.', { request_id: requestId });
  }

  let config = null;
  let storageEngine = 'NONE';

  if (env.GARI_BRIDGE_D1) {
    try {
      config = await env.GARI_BRIDGE_D1.prepare("SELECT * FROM tunnel_state WHERE id = 'active'").first();
      storageEngine = 'D1';
    } catch (_) {}
  } else if (env.GARI_BRIDGE_KV) {
    const rawConfig = await env.GARI_BRIDGE_KV.get('TUNNEL_UPSTREAM_CONFIG');
    config = rawConfig ? JSON.parse(rawConfig) : null;
    storageEngine = 'KV';
  }

  return jsonResponse(200, 'STATUS_OK', 'Chi tiết cấu hình cầu nối.', {
    storage_engine: storageEngine,
    config,
    circuit_breaker: circuitBreaker,
    request_id: requestId,
  });
}

async function getUpstreamOrigin(env) {
  const now = Date.now();
  if (cachedUpstream && now < cacheExpiry) {
    return cachedUpstream;
  }

  // 1. Try D1 if bound
  if (env.GARI_BRIDGE_D1) {
    try {
      const row = await env.GARI_BRIDGE_D1.prepare("SELECT origin FROM tunnel_state WHERE id = 'active'").first();
      if (row && row.origin) {
        cachedUpstream = row.origin;
        cacheExpiry = now + 30000; // Cache 30s
        return cachedUpstream;
      }
    } catch (_) {}
  }

  // 2. Fallback to KV
  if (env.GARI_BRIDGE_KV) {
    const raw = await env.GARI_BRIDGE_KV.get('TUNNEL_UPSTREAM_CONFIG');
    if (!raw) return null;
    try {
      const parsed = JSON.parse(raw);
      cachedUpstream = parsed.origin;
      cacheExpiry = now + 30000; // Cache 30s
      return cachedUpstream;
    } catch (_) {
      return null;
    }
  }

  return null;
}

function recordFailure() {
  circuitBreaker.failures = Math.min(circuitBreaker.failures + 1, CIRCUIT_THRESHOLD + 5);
  circuitBreaker.lastFailure = Date.now();
  if (circuitBreaker.failures >= CIRCUIT_THRESHOLD) {
    circuitBreaker.state = 'OPEN';
  }
}

function jsonResponse(status, code, message, extra = {}) {
  return new Response(
    JSON.stringify({
      success: status >= 200 && status < 300,
      code,
      message,
      timestamp: new Date().toISOString(),
      ...extra,
    }),
    {
      status,
      headers: {
        'Content-Type': 'application/json; charset=utf-8',
        'Access-Control-Allow-Origin': '*',
      },
    }
  );
}
