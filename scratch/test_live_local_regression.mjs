import http from 'http';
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
    on: (evt, cb) => {
      if (evt === 'end') setTimeout(cb, 5);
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

async function run() {
  console.log('Testing Gateway -> Live Local AI Worker (127.0.0.1:8000)...');
  process.env.VERCEL_BACKEND_API_URL = 'http://127.0.0.1:8000';
  delete process.env.AI_BRIDGE_URL;

  // 1. Health check through Gateway
  const { req: hReq, res: hRes } = createMockReqRes({
    method: 'GET',
    query: { path: ['health'] }
  });
  await new Promise(r => { hRes.onEnd = r; gatewayHandler(hReq, hRes); });
  const hJson = hRes.getJson();
  console.log('Gateway Health Check:', JSON.stringify(hJson, null, 2));
  assert.strictEqual(hRes.statusCode, 200);
  assert.strictEqual(hJson.status, 'healthy');
  assert.strictEqual(hJson.services.ai_worker.status, 'healthy');
  assert.strictEqual(hJson.services.model_readiness.status, 'ready');
  assert.strictEqual(hJson.services.inference_readiness.status, 'ready');
  console.log('✅ Health Check Gateway -> Local Worker: PASS');

  // 2. Quota check through Gateway
  const { req: qReq, res: qRes } = createMockReqRes({
    method: 'GET',
    query: { path: ['user', 'quota'] }
  });
  await new Promise(r => { qRes.onEnd = r; gatewayHandler(qReq, qRes); });
  const qJson = qRes.getJson();
  console.log('Gateway Quota Check:', JSON.stringify(qJson, null, 2));
  assert.strictEqual(qRes.statusCode, 200);
  assert.strictEqual(qJson.success, true);
  assert.ok(qJson.quota, 'Must contain quota');
  assert.strictEqual(qJson.quota.quota_limit, 5);
  console.log('✅ Quota Check Gateway -> Local Worker: PASS');

  console.log('\n🎉 ALL LIVE GATEWAY REGRESSION TESTS PASSED!');
}

run().catch(e => {
  console.error(e);
  process.exit(1);
});
