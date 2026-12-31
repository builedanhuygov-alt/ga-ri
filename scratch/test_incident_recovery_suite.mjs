import http from 'http';
import assert from 'assert';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// Import the gateway handler
import gatewayHandler from '../api/[...path].js';

function createMockReqRes(options) {
  const req = {
    method: options.method || 'GET',
    url: options.url || '/',
    query: options.query || {},
    headers: options.headers || {},
    body: options.body || null,
    socket: { remoteAddress: '127.0.0.1' },
    on: (evt, cb) => {
      if (evt === 'end') setTimeout(cb, 10);
    }
  };

  const res = {
    statusCode: 200,
    headers: {},
    bodyChunks: [],
    headersSent: false,
    _events: {},
    on(event, handler) {
      if (!this._events[event]) this._events[event] = [];
      this._events[event].push(handler);
      return this;
    },
    emit(event, ...args) {
      if (this._events[event]) {
        this._events[event].forEach(h => h(...args));
      }
    },
    setHeader(key, value) {
      this.headers[key.toLowerCase()] = value;
    },
    write(chunk) {
      if (chunk) this.bodyChunks.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk));
      return true;
    },
    end(chunk) {
      if (chunk) this.bodyChunks.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk));
      this.headersSent = true;
      this.emit('finish');
      if (this.onEnd) this.onEnd(this);
    },
    getBody() {
      const buf = Buffer.concat(this.bodyChunks);
      return buf.toString('utf-8');
    },
    getJson() {
      try {
        return JSON.parse(this.getBody());
      } catch (e) {
        return null;
      }
    }
  };

  return { req, res };
}

async function runTest(name, fn) {
  try {
    await fn();
    console.log(`  ✅ PASS: ${name}`);
    return true;
  } catch (err) {
    console.error(`  ❌ FAIL: ${name}\n     ${err.stack || err.message}`);
    return false;
  }
}

async function main() {
  console.log('========================================================');
  console.log('🧪 GARI INCIDENT RECOVERY SUITE — PHASES A, B, C (LOCAL)');
  console.log('========================================================\n');

  let total = 0;
  let passed = 0;

  // TEST 1: Gateway OPTIONS preflight CORS check
  total++;
  if (await runTest('Gateway OPTIONS CORS Preflight returns 204 with proper headers', async () => {
    const { req, res } = createMockReqRes({ method: 'OPTIONS' });
    await new Promise(resolve => {
      res.onEnd = resolve;
      gatewayHandler(req, res);
    });
    assert.strictEqual(res.statusCode, 204);
    assert.strictEqual(res.headers['access-control-allow-origin'], '*');
    assert.ok(res.headers['access-control-allow-headers'].includes('X-Gari-API-Key'));
    assert.ok(res.headers['access-control-allow-headers'].includes('X-Client-Id'));
  })) passed++;

  // TEST 2: Multi-layer Health Check when Upstream Offline
  total++;
  if (await runTest('Gateway Health Check correctly reports degraded and conceals secrets', async () => {
    // Set environment to simulate dead upstream
    process.env.VERCEL_BACKEND_API_URL = 'http://127.0.0.1:59999'; // Non-existent local port
    delete process.env.AI_BRIDGE_URL;
    delete process.env.AUTH_SERVER_URL;

    const { req, res } = createMockReqRes({
      method: 'GET',
      query: { path: ['health'] }
    });
    await new Promise(resolve => {
      res.onEnd = resolve;
      gatewayHandler(req, res);
    });

    assert.strictEqual(res.statusCode, 200);
    const body = res.getJson();
    assert.ok(body, 'Response must be valid JSON');
    assert.strictEqual(body.status, 'degraded', 'Overall status must be degraded when AI worker is offline');
    assert.strictEqual(body.services.gateway.status, 'healthy');
    assert.strictEqual(body.services.ai_worker.status, 'offline');
    assert.strictEqual(body.services.inference_readiness.status, 'standby');
    assert.strictEqual(body.services.model_readiness.status, 'standby');

    // Security check: no secret or URL leakage
    const raw = res.getBody();
    assert.ok(!raw.includes('59999'), 'Internal port must not be leaked');
    assert.ok(!raw.includes('trycloudflare'), 'Tunnel URLs must not be leaked');
  })) passed++;

  // TEST 3: Quota Service Offline Error Mapping
  total++;
  if (await runTest('GET /api/user/quota returns 503 QUOTA_SERVICE_UNAVAILABLE on connection failure', async () => {
    process.env.VERCEL_BACKEND_API_URL = 'http://127.0.0.1:59999';

    const { req, res } = createMockReqRes({
      method: 'GET',
      query: { path: ['user', 'quota'] }
    });
    await new Promise(resolve => {
      res.onEnd = resolve;
      gatewayHandler(req, res);
    });

    assert.strictEqual(res.statusCode, 503);
    const body = res.getJson();
    assert.strictEqual(body.success, false);
    assert.strictEqual(body.code, 'QUOTA_SERVICE_UNAVAILABLE');
    assert.ok(body.detail.includes('hạn ngạch'));
    assert.ok(!body.detail.includes('xác thực'), 'Must not confuse user with auth server error');
  })) passed++;

  // TEST 4: Diagnosis Service Offline Error Mapping
  total++;
  if (await runTest('POST /api/plant/diagnose returns 503 AI_INFERENCE_STANDBY with explicit message', async () => {
    process.env.VERCEL_BACKEND_API_URL = 'http://127.0.0.1:59999';

    const { req, res } = createMockReqRes({
      method: 'POST',
      query: { path: ['plant', 'diagnose'] },
      headers: { 'content-type': 'application/json' },
      body: Buffer.from(JSON.stringify({ test: true }))
    });
    await new Promise(resolve => {
      res.onEnd = resolve;
      gatewayHandler(req, res);
    });

    assert.strictEqual(res.statusCode, 503);
    const body = res.getJson();
    assert.strictEqual(body.success, false);
    assert.strictEqual(body.code, 'AI_INFERENCE_STANDBY');
    assert.ok(body.detail.includes('Dịch vụ phân tích hiện không khả dụng'));
  })) passed++;

  // TEST 5: Predict Service Offline Error Mapping
  total++;
  if (await runTest('POST /api/predict returns 503 AI_INFERENCE_STANDBY', async () => {
    process.env.VERCEL_BACKEND_API_URL = 'http://127.0.0.1:59999';

    const { req, res } = createMockReqRes({
      method: 'POST',
      query: { path: ['predict'] },
      headers: { 'content-type': 'application/json' },
      body: Buffer.from(JSON.stringify({ test: true }))
    });
    await new Promise(resolve => {
      res.onEnd = resolve;
      gatewayHandler(req, res);
    });

    assert.strictEqual(res.statusCode, 503);
    const body = res.getJson();
    assert.strictEqual(body.code, 'AI_INFERENCE_STANDBY');
  })) passed++;

  // TEST 6: Static Frontend Markup Audit for Quota Widget
  total++;
  if (await runTest('frontend2/predict.html initial DOM markup starts in pill-outline state', async () => {
    const htmlPath = path.join(__dirname, '..', 'frontend2', 'predict.html');
    const html = fs.readFileSync(htmlPath, 'utf-8');

    assert.ok(
      html.includes('id="quotaBadgePill" class="pill pill-outline"'),
      'quotaBadgePill must initialize with pill-outline, not misleading pill-success'
    );
    assert.ok(!html.includes('id="quotaBadgePill" class="pill pill-success">Đang tải lượt...'),
      'Must not have pill-success with loading text'
    );
  })) passed++;

  // TEST 7: Frontend Script Inspection for Quota Functionality
  total++;
  if (await runTest('frontend2/predict.html loadQuotaStatus() satisfies all Phase A requirements', async () => {
    const htmlPath = path.join(__dirname, '..', 'frontend2', 'predict.html');
    const html = fs.readFileSync(htmlPath, 'utf-8');

    // 1. Must use AbortController and timeout
    assert.ok(html.includes('quotaAbortController'), 'Must have quotaAbortController');
    assert.ok(html.includes('quotaTimeoutTimer'), 'Must have quotaTimeoutTimer');

    // 2. Must handle 401/403, 429, and 5xx
    assert.ok(html.includes('res.status === 401 || res.status === 403'), 'Must handle 401/403');
    assert.ok(html.includes('res.status === 429'), 'Must handle 429');
    assert.ok(html.includes('⚠️ Không thể tải lượt phân loại'), 'Must display exact 5xx error text');

    // 3. Must have retry button
    assert.ok(html.includes('btnRetryQuota'), 'Must bind retry button for quota');

    // 4. Must NOT have undeclared fd in loadQuotaStatus
    const fnStart = html.indexOf('async function loadQuotaStatus()');
    const fnEnd = html.indexOf('function updateQuotaUI(quota)');
    const fnBody = html.slice(fnStart, fnEnd);
    assert.ok(!fnBody.includes('fd.append'), 'Must not reference undeclared fd in loadQuotaStatus');

    // 5. Must fail closed: sets currentQuotaData = null on error
    assert.ok(fnBody.includes('currentQuotaData = null'), 'Must set currentQuotaData = null on error');
  })) passed++;

  // TEST 8: Gateway preserves Client Forwarding headers
  total++;
  if (await runTest('Gateway injects and forwards x-forwarded-for and x-forwarded-proto', async () => {
    // Create an echo HTTP server locally
    const echoServer = http.createServer((req, res) => {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({
        headers: req.headers,
        url: req.url,
        method: req.method
      }));
    });

    await new Promise(resolve => echoServer.listen(0, '127.0.0.1', resolve));
    const port = echoServer.address().port;

    try {
      process.env.VERCEL_BACKEND_API_URL = `http://127.0.0.1:${port}`;
      const { req, res } = createMockReqRes({
        method: 'GET',
        query: { path: ['user', 'quota'] },
        headers: {
          'authorization': 'Bearer test-token-123',
          'x-client-id': 'client-device-xyz'
        }
      });

      await new Promise(resolve => {
        res.onEnd = resolve;
        gatewayHandler(req, res);
      });

      assert.strictEqual(res.statusCode, 200);
      const data = res.getJson();
      assert.strictEqual(data.headers['authorization'], 'Bearer test-token-123');
      assert.strictEqual(data.headers['x-client-id'], 'client-device-xyz');
      assert.ok(data.headers['x-forwarded-for'], 'Must forward x-forwarded-for');
      assert.ok(data.headers['x-forwarded-proto'], 'Must forward x-forwarded-proto');
      assert.strictEqual(data.url, '/api/user/quota');
    } finally {
      await new Promise(resolve => echoServer.close(resolve));
    }
  })) passed++;

  // TEST 9: Health check with simulated healthy AI Worker and Auth Server
  total++;
  if (await runTest('Gateway Health Check reports healthy when both Auth and AI Worker are healthy', async () => {
    // Simulated healthy upstream AI server
    const fakeAiServer = http.createServer((req, res) => {
      if (req.url === '/api/health') {
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({
          status: 'healthy',
          services: {
            backend_runtime: 'healthy',
            ai_inference: 'healthy'
          }
        }));
      } else {
        res.writeHead(404);
        res.end();
      }
    });

    // Simulated healthy Auth server
    const fakeAuthServer = http.createServer((req, res) => {
      if (req.url === '/api/health') {
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ status: 'healthy', service: 'Auth' }));
      } else {
        res.writeHead(404);
        res.end();
      }
    });

    await Promise.all([
      new Promise(r => fakeAiServer.listen(0, '127.0.0.1', r)),
      new Promise(r => fakeAuthServer.listen(0, '127.0.0.1', r))
    ]);

    const aiPort = fakeAiServer.address().port;
    const authPort = fakeAuthServer.address().port;

    try {
      process.env.VERCEL_BACKEND_API_URL = `http://127.0.0.1:${aiPort}`;
      process.env.AUTH_SERVER_URL = `http://127.0.0.1:${authPort}`;

      const { req, res } = createMockReqRes({
        method: 'GET',
        query: { path: ['health'] }
      });

      await new Promise(resolve => {
        res.onEnd = resolve;
        gatewayHandler(req, res);
      });

      assert.strictEqual(res.statusCode, 200);
      const data = res.getJson();
      assert.strictEqual(data.status, 'healthy');
      assert.strictEqual(data.services.gateway.status, 'healthy');
      assert.strictEqual(data.services.auth_server.status, 'healthy');
      assert.strictEqual(data.services.ai_bridge.status, 'healthy');
      assert.strictEqual(data.services.ai_worker.status, 'healthy');
      assert.strictEqual(data.services.model_readiness.status, 'ready');
      assert.strictEqual(data.services.inference_readiness.status, 'ready');
    } finally {
      await Promise.all([
        new Promise(r => fakeAiServer.close(r)),
        new Promise(r => fakeAuthServer.close(r))
      ]);
    }
  })) passed++;

  console.log('\n--------------------------------------------------------');
  console.log(`Results: ${passed}/${total} tests passed (${Math.round((passed / total) * 100)}%)`);
  console.log('--------------------------------------------------------\n');

  if (passed !== total) {
    process.exit(1);
  }
}

main().catch(err => {
  console.error('Fatal test runner error:', err);
  process.exit(1);
});
