import assert from 'assert';
import gatewayHandler from '../api/[...path].js';

function createMockReqRes(options) {
  const req = {
    method: options.method || 'GET',
    url: options.url || '/',
    query: options.query || {},
    headers: options.headers || {},
    body: options.body || null,
    socket: { remoteAddress: '127.0.0.1' },
    on: (evt, cb) => { if (evt === 'end') setTimeout(cb, 5); }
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
    setHeader(key, value) { this.headers[key.toLowerCase()] = value; },
    write(chunk) { if (chunk) this.bodyChunks.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk)); return true; },
    end(chunk) {
      if (chunk) this.bodyChunks.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk));
      this.headersSent = true;
      this.emit('finish');
      if (this.onEnd) this.onEnd(this);
    },
    getBody() { return Buffer.concat(this.bodyChunks).toString('utf-8'); },
    getJson() { try { return JSON.parse(this.getBody()); } catch (_) { return null; } }
  };

  return { req, res };
}

async function run() {
  console.log('Testing Authentication Regression on Gateway...');

  // 1. Test /api/auth/firebase-config
  const { req: fbReq, res: fbRes } = createMockReqRes({
    method: 'GET',
    query: { path: ['auth', 'firebase-config'] }
  });
  await new Promise(r => { fbRes.onEnd = r; gatewayHandler(fbReq, fbRes); });
  assert.strictEqual(fbRes.statusCode, 200);
  const fbJson = fbRes.getJson();
  assert.strictEqual(fbJson.success, true);
  assert.ok(fbJson.config, 'Firebase config object must exist');
  console.log('✅ /api/auth/firebase-config direct handler: PASS');

  // 2. Test fail-closed on auth route when Auth server is offline
  process.env.AUTH_SERVER_URL = 'http://127.0.0.1:59998';
  const { req: aReq, res: aRes } = createMockReqRes({
    method: 'POST',
    query: { path: ['auth', 'login'] },
    headers: { 'content-type': 'application/json' },
    body: Buffer.from(JSON.stringify({ email: 'test@example.com', password: 'secret' }))
  });
  await new Promise(r => { aRes.onEnd = r; gatewayHandler(aReq, aRes); });
  assert.strictEqual(aRes.statusCode, 503);
  const aJson = aRes.getJson();
  assert.strictEqual(aJson.code, 'BACKEND_UNAVAILABLE');
  assert.ok(aJson.detail.includes('xác thực'), 'Auth routes must fail closed with auth message');
  console.log('✅ /api/auth/login fail-closed protection: PASS');

  console.log('🎉 ALL AUTH REGRESSION CHECKS PASSED!');
}

run().catch(e => {
  console.error(e);
  process.exit(1);
});
