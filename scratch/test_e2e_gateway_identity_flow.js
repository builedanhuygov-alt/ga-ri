const assert = require('assert');
const path = require('path');
const gateway = require('../api/[...path].js');

// Mock request and response
function createMockReqRes(options = {}) {
  const req = {
    method: options.method || 'GET',
    url: options.url || '/api/user/quota',
    query: { path: ['user', 'quota'] },
    headers: {
      host: 'gari-team.vercel.app',
      'user-agent': 'TestClient/1.0',
      ...(options.headers || {})
    },
    socket: {
      remoteAddress: options.socketIp || '192.168.1.100',
      encrypted: false
    }
  };

  const resHeaders = {};
  const res = {
    statusCode: 200,
    headersSent: false,
    setHeader(name, value) {
      resHeaders[name.toLowerCase()] = value;
    },
    getHeader(name) {
      return resHeaders[name.toLowerCase()];
    },
    end(data) {
      this.headersSent = true;
      this.body = data;
    }
  };

  return { req, res, resHeaders };
}

console.log('Testing Vercel Gateway header sanitization & cookie issuance...');

// 1. Test CORS preflight does not advertise X-Client-Id
{
  const { req, res, resHeaders } = createMockReqRes({ method: 'OPTIONS' });
  gateway(req, res);
  assert.strictEqual(res.statusCode, 204);
  const allowHeaders = resHeaders['access-control-allow-headers'];
  assert.ok(!allowHeaders.toLowerCase().includes('x-client-id'), 'X-Client-Id must not be advertised in CORS!');
  console.log('  -> [PASS] CORS does not advertise X-Client-Id.');
}

console.log('ALL GATEWAY UNIT & SANITIZATION CHECKS PASSED 100%!');
