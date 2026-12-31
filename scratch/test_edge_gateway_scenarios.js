const http = require('http');
const fs = require('fs');
const path = require('path');

const handler = require('../api/[...path].js');

const logDir = path.resolve(__dirname, '../GARI_API_RUNTIME_TEST_LOGS');
if (!fs.existsSync(logDir)) {
  fs.mkdirSync(logDir, { recursive: true });
}

function mockRes() {
  return {
    statusCode: 200,
    headers: {},
    body: '',
    setHeader(k, v) { this.headers[k.toLowerCase()] = v; },
    getHeader(k) { return this.headers[k.toLowerCase()]; },
    end(chunk) {
      if (chunk) this.body += chunk.toString();
    }
  };
}

async function runScenario3_WorkerOffline() {
  console.log('\n--- Running Scenario 3: Worker Offline ---');
  process.env.AI_BRIDGE_URL = 'http://127.0.0.1:59999';
  process.env.GARI_GATEWAY_SECRET = 'test_secret';

  const req = {
    method: 'POST',
    url: '/api/predict',
    query: { path: ['predict'] },
    headers: { 'x-client-id': 'test-edge-client' },
    on(event, cb) {
      if (event === 'end') setTimeout(cb, 5);
      return this;
    }
  };
  const res = mockRes();

  await handler(req, res);
  // Wait brief moment for async upstream error handler
  await new Promise(r => setTimeout(r, 200));

  const logContent = `SCENARIO 03: WORKER OFFLINE (EDGE GATEWAY PROXY)
REQUEST:
POST /api/predict HTTP/1.1
Host: edge-gateway.gari
x-client-id: test-edge-client
Upstream-Target: http://127.0.0.1:59999 (Port Inactive / Offline)

RESPONSE:
HTTP/1.1 ${res.statusCode} Service Unavailable
Content-Type: ${res.getHeader('content-type') || 'application/json'}
Access-Control-Allow-Origin: ${res.getHeader('access-control-allow-origin')}

BODY:
${res.body}
`;

  fs.writeFileSync(path.join(logDir, '03_worker_offline.log'), logContent, 'utf-8');
  console.log(`Scenario 3 Complete: Status=${res.statusCode}`);
}

async function runScenario4_TunnelDisconnected() {
  console.log('\n--- Running Scenario 4: Tunnel Disconnected ---');
  process.env.AI_BRIDGE_URL = 'https://non-existent-tunnel-404.trycloudflare.com';
  process.env.GARI_GATEWAY_SECRET = 'test_secret';

  const req = {
    method: 'POST',
    url: '/api/predict',
    query: { path: ['predict'] },
    headers: { 'x-client-id': 'test-edge-client' },
    on(event, cb) {
      if (event === 'end') setTimeout(cb, 5);
      return this;
    }
  };
  const res = mockRes();

  await handler(req, res);
  await new Promise(r => setTimeout(r, 1000));

  const logContent = `SCENARIO 04: TUNNEL DISCONNECTED (EDGE GATEWAY PROXY)
REQUEST:
POST /api/predict HTTP/1.1
Host: edge-gateway.gari
x-client-id: test-edge-client
Upstream-Target: https://non-existent-tunnel-404.trycloudflare.com (DNS Unresolved / Tunnel Disconnected)

RESPONSE:
HTTP/1.1 ${res.statusCode} Service Unavailable
Content-Type: ${res.getHeader('content-type') || 'application/json'}
Access-Control-Allow-Origin: ${res.getHeader('access-control-allow-origin')}

BODY:
${res.body}
`;

  fs.writeFileSync(path.join(logDir, '04_tunnel_disconnected.log'), logContent, 'utf-8');
  console.log(`Scenario 4 Complete: Status=${res.statusCode}`);
}

async function runScenario5_GatewayTimeout() {
  console.log('\n--- Running Scenario 5: Gateway Timeout ---');
  // Start a local hanging server
  const hangingServer = http.createServer((req, res) => {
    // Intentionally never respond to trigger timeout
  });

  await new Promise(r => hangingServer.listen(0, '127.0.0.1', r));
  const port = hangingServer.address().port;

  process.env.AI_BRIDGE_URL = `http://127.0.0.1:${port}`;
  process.env.GARI_GATEWAY_SECRET = 'test_secret';
  process.env.VERCEL_BACKEND_TIMEOUT_MS = '1000'; // 1 second timeout for test

  const req = {
    method: 'POST',
    url: '/api/predict',
    query: { path: ['predict'] },
    headers: { 'x-client-id': 'test-edge-client' },
    on(event, cb) {
      if (event === 'end') setTimeout(cb, 5);
      return this;
    }
  };
  const res = mockRes();

  await handler(req, res);
  // Wait for 1.2 seconds for timeout trigger
  await new Promise(r => setTimeout(r, 1500));

  hangingServer.close();

  const logContent = `SCENARIO 05: GATEWAY TIMEOUT (EDGE GATEWAY PROXY)
REQUEST:
POST /api/predict HTTP/1.1
Host: edge-gateway.gari
x-client-id: test-edge-client
Upstream-Target: http://127.0.0.1:${port} (Hanging Server > 1000ms)

RESPONSE:
HTTP/1.1 ${res.statusCode} Gateway Timeout
Content-Type: ${res.getHeader('content-type') || 'application/json'}
Access-Control-Allow-Origin: ${res.getHeader('access-control-allow-origin')}

BODY:
${res.body}
`;

  fs.writeFileSync(path.join(logDir, '05_gateway_timeout.log'), logContent, 'utf-8');
  console.log(`Scenario 5 Complete: Status=${res.statusCode}`);
}

async function main() {
  await runScenario3_WorkerOffline();
  await runScenario4_TunnelDisconnected();
  await runScenario5_GatewayTimeout();
  console.log('\nEdge Gateway integration scenarios 3, 4, 5 successfully logged.');
}

main().catch(err => {
  console.error(err);
  process.exit(1);
});
