/**
 * Comprehensive Automated Test Suite for Vercel Proxy (api/[...path].js)
 * Tests Scenarios 16 - 21:
 * 16. Correct path forwarding
 * 17. Correct method forwarding
 * 18. Correct request body forwarding
 * 19. Response status preservation
 * 20. Missing backend configuration
 * 21. Upstream connection failure
 */

const http = require('http');
const handler = require('../api/[...path].js');

let mockServer;
let mockServerPort;
let capturedRequests = [];

function createMockUpstreamServer() {
  return new Promise((resolve) => {
    mockServer = http.createServer((req, res) => {
      let body = [];
      req.on('data', chunk => body.push(chunk));
      req.on('end', () => {
        const rawBody = Buffer.concat(body).toString('utf-8');
        capturedRequests.push({
          method: req.method,
          url: req.url,
          headers: req.headers,
          body: rawBody
        });

        // Custom routing for test scenarios
        if (req.url.startsWith('/api/test-404')) {
          res.writeHead(404, { 'Content-Type': 'application/json' });
          return res.end(JSON.stringify({ error: 'Not found' }));
        }
        if (req.url.startsWith('/api/test-status/')) {
          const status = parseInt(req.url.split('/api/test-status/')[1], 10) || 200;
          res.writeHead(status, { 'Content-Type': 'application/json' });
          return res.end(JSON.stringify({ customStatus: status }));
        }

        res.writeHead(200, { 'Content-Type': 'application/json', 'X-Upstream-Header': 'Verified' });
        res.end(JSON.stringify({ success: true, path: req.url, method: req.method, receivedBody: rawBody }));
      });
    });

    mockServer.listen(0, '127.0.0.1', () => {
      mockServerPort = mockServer.address().port;
      resolve();
    });
  });
}

function mockRes() {
  return {
    statusCode: 200,
    headers: {},
    headersSent: false,
    bodyChunks: [],
    setHeader(k, v) {
      this.headers[k.toLowerCase()] = v;
    },
    getHeader(k) {
      return this.headers[k.toLowerCase()];
    },
    writeHead(code, headers = {}) {
      this.statusCode = code;
      for (const [k, v] of Object.entries(headers)) {
        this.setHeader(k, v);
      }
    },
    write(chunk) {
      this.bodyChunks.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk));
    },
    end(data) {
      if (data) {
        this.bodyChunks.push(Buffer.isBuffer(data) ? data : Buffer.from(data));
      }
      this.headersSent = true;
    },
    getBody() {
      return Buffer.concat(this.bodyChunks).toString('utf-8');
    },
    getJson() {
      try {
        return JSON.parse(this.getBody());
      } catch (_) {
        return null;
      }
    }
  };
}

function invokeHandler(req, res) {
  return new Promise((resolve) => {
    const origEnd = res.end.bind(res);
    res.end = function(...args) {
      origEnd(...args);
      resolve();
    };
    handler(req, res);
  });
}

async function runTests() {
  console.log('==================================================================');
  console.log('>> VERCEL PROXY AUTOMATED TEST SUITE (TESTS 16 - 21)');
  console.log('==================================================================');

  await createMockUpstreamServer();
  const upstreamBase = `http://127.0.0.1:${mockServerPort}`;

  let passed = 0;
  let total = 0;

  function assert(cond, desc) {
    total++;
    if (cond) {
      console.log(`[PASS] ${desc}`);
      passed++;
    } else {
      console.error(`[FAIL] ${desc}`);
    }
  }

  // -------------------------------------------------------------
  // Test 16: Correct path forwarding
  // -------------------------------------------------------------
  {
    process.env.VERCEL_BACKEND_API_URL = upstreamBase;
    capturedRequests = [];
    const req = {
      method: 'GET',
      url: '/api/plant/diagnose?crop=tomato&mode=auto',
      query: { path: ['plant', 'diagnose'] },
      headers: { host: 'localhost' },
      socket: { remoteAddress: '127.0.0.1' }
    };
    const res = mockRes();
    await invokeHandler(req, res);
    
    assert(capturedRequests.length === 1, 'Test 16.1: Proxy dispatched request to upstream');
    assert(capturedRequests[0].url === '/api/plant/diagnose?crop=tomato&mode=auto', `Test 16.2: Forwarded exact path and query (received: ${capturedRequests[0]?.url})`);
  }

  // -------------------------------------------------------------
  // Test 17: Correct method forwarding
  // -------------------------------------------------------------
  {
    process.env.VERCEL_BACKEND_API_URL = upstreamBase;
    for (const m of ['GET', 'POST', 'PUT', 'DELETE']) {
      capturedRequests = [];
      const req = {
        method: m,
        url: `/api/test-method-${m}`,
        query: { path: [`test-method-${m}`] },
        headers: { host: 'localhost' },
        socket: { remoteAddress: '127.0.0.1' },
        body: m === 'GET' ? undefined : JSON.stringify({ m })
      };
      const res = mockRes();
      await invokeHandler(req, res);
      assert(capturedRequests[0]?.method === m, `Test 17: Forwarded HTTP method ${m}`);
    }
  }

  // -------------------------------------------------------------
  // Test 18: Correct request body forwarding
  // -------------------------------------------------------------
  {
    process.env.VERCEL_BACKEND_API_URL = upstreamBase;
    capturedRequests = [];
    const payloadStr = JSON.stringify({ test_field: 'agritech_gari_sample', timestamp: Date.now() });
    const req = {
      method: 'POST',
      url: '/api/plant/diagnose',
      query: { path: ['plant', 'diagnose'] },
      headers: { 'content-type': 'application/json', host: 'localhost' },
      socket: { remoteAddress: '127.0.0.1' },
      body: payloadStr
    };
    const res = mockRes();
    await invokeHandler(req, res);

    assert(capturedRequests[0]?.body === payloadStr, 'Test 18: Upstream received full forwarded request body intact');
  }

  // -------------------------------------------------------------
  // Test 19: Response status preservation
  // -------------------------------------------------------------
  {
    process.env.VERCEL_BACKEND_API_URL = upstreamBase;
    for (const st of [200, 201, 400, 404, 429, 500]) {
      const req = {
        method: 'GET',
        url: `/api/test-status/${st}`,
        query: { path: ['test-status', String(st)] },
        headers: { host: 'localhost' },
        socket: { remoteAddress: '127.0.0.1' }
      };
      const res = mockRes();
      await invokeHandler(req, res);
      assert(res.statusCode === st, `Test 19: Upstream HTTP ${st} preserved through proxy (got ${res.statusCode})`);
    }
  }

  // -------------------------------------------------------------
  // Test 20: Missing backend configuration
  // -------------------------------------------------------------
  {
    delete process.env.VERCEL_BACKEND_API_URL;
    delete process.env.AI_BRIDGE_URL;
    const oldNodeEnv = process.env.NODE_ENV;
    const oldVercelEnv = process.env.VERCEL_ENV;
    process.env.NODE_ENV = 'production';
    process.env.VERCEL_ENV = 'production';

    const reqQuota = {
      method: 'GET',
      url: '/api/user/quota',
      query: { path: ['user', 'quota'] },
      headers: { host: 'localhost' },
      socket: { remoteAddress: '127.0.0.1' }
    };
    const resQuota = mockRes();
    await handler(reqQuota, resQuota);
    const jsonQuota = resQuota.getJson();

    assert(resQuota.statusCode === 503, 'Test 20.1: Missing backend configuration returns 503');
    assert(jsonQuota?.code === 'QUOTA_SERVICE_UNAVAILABLE', `Test 20.2: Quota route returns QUOTA_SERVICE_UNAVAILABLE code (got ${jsonQuota?.code})`);

    const reqDiag = {
      method: 'POST',
      url: '/api/plant/diagnose',
      query: { path: ['plant', 'diagnose'] },
      headers: { host: 'localhost' },
      socket: { remoteAddress: '127.0.0.1' }
    };
    const resDiag = mockRes();
    await handler(reqDiag, resDiag);
    const jsonDiag = resDiag.getJson();

    assert(resDiag.statusCode === 503, 'Test 20.3: Missing backend configuration for diagnose returns 503');
    assert(jsonDiag?.code === 'AI_INFERENCE_STANDBY', `Test 20.4: Diagnosis route returns AI_INFERENCE_STANDBY code (got ${jsonDiag?.code})`);

    process.env.NODE_ENV = oldNodeEnv;
    process.env.VERCEL_ENV = oldVercelEnv;
  }

  // -------------------------------------------------------------
  // Test 21: Upstream connection failure
  // -------------------------------------------------------------
  {
    // Point to non-routable closed local port
    process.env.VERCEL_BACKEND_API_URL = 'http://127.0.0.1:59999';
    const req = {
      method: 'POST',
      url: '/api/plant/diagnose',
      query: { path: ['plant', 'diagnose'] },
      headers: { host: 'localhost' },
      socket: { remoteAddress: '127.0.0.1' },
      body: ''
    };
    const res = mockRes();
    await invokeHandler(req, res);
    const json = res.getJson();

    assert(res.statusCode === 503, 'Test 21.1: Upstream connection failure returns 503');
    assert(json?.code === 'AI_INFERENCE_STANDBY', `Test 21.2: Connection failure reports standby safely (got ${json?.code})`);
  }

  mockServer.close();
  console.log('==================================================================');
  console.log(`VERCEL PROXY TEST RESULTS: ${passed}/${total} PASSED`);
  console.log('==================================================================');
  if (passed !== total) process.exit(1);
}

runTests().catch(err => {
  console.error('Test execution error:', err);
  process.exit(1);
});
