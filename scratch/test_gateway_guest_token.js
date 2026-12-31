const crypto = require('crypto');
const assert = require('assert');

function timingSafeCheckHmac(secret, payloadB64, sigB64) {
  if (!secret || !payloadB64 || !sigB64) return false;
  try {
    const expectedSig = crypto.createHmac('sha256', secret).update(payloadB64).digest('base64url');
    const a = Buffer.from(sigB64);
    const b = Buffer.from(expectedSig);
    if (a.length !== b.length) return false;
    return crypto.timingSafeEqual(a, b);
  } catch (_) {
    return false;
  }
}

function verifyGuestToken(rawToken, currentSecret, previousSecret) {
  if (!rawToken || typeof rawToken !== 'string') return null;
  const parts = rawToken.split('.');
  if (parts.length !== 2) return null;
  const [payloadB64, sigB64] = parts;
  if (!payloadB64 || !sigB64) return null;

  let validSig = timingSafeCheckHmac(currentSecret, payloadB64, sigB64);
  if (!validSig && previousSecret) {
    validSig = timingSafeCheckHmac(previousSecret, payloadB64, sigB64);
  }
  if (!validSig) return null;

  try {
    const jsonStr = Buffer.from(payloadB64, 'base64url').toString('utf-8');
    const payload = JSON.parse(jsonStr);
    const now = Math.floor(Date.now() / 1000);

    if (payload.purpose !== 'gari_guest_identity') return null;
    if (payload.audience !== 'gari_api') return null;
    if (typeof payload.exp !== 'number' || payload.exp <= now) return null;
    if (typeof payload.gid !== 'string' || payload.gid.length === 0 || payload.gid.length > 64) return null;
    if (!/^[a-zA-Z0-9_-]+$/.test(payload.gid)) return null;

    return payload.gid;
  } catch (_) {
    return null;
  }
}

function mintGuestToken(secret, customGid = null, customExp = null, customAud = 'gari_api', customPurp = 'gari_guest_identity') {
  const gid = customGid || crypto.randomUUID();
  const now = Math.floor(Date.now() / 1000);
  const payload = {
    gid,
    iat: now,
    exp: customExp !== null ? customExp : now + 86400,
    purpose: customPurp,
    audience: customAud
  };
  const payloadB64 = Buffer.from(JSON.stringify(payload)).toString('base64url');
  const sig = crypto.createHmac('sha256', secret).update(payloadB64).digest('base64url');
  return { gid, token: `${payloadB64}.${sig}` };
}

// Tests
const sec1 = 'secret_key_current_123';
const sec2 = 'secret_key_previous_456';

// 1. Valid token
const m1 = mintGuestToken(sec1, 'gid-node-1');
assert.strictEqual(verifyGuestToken(m1.token, sec1), 'gid-node-1');

// 2. Tampered signature
const parts = m1.token.split('.');
assert.strictEqual(verifyGuestToken(`${parts[0]}.wrongsig`, sec1), null);

// 3. Expired
const mExpired = mintGuestToken(sec1, 'gid-node-2', Math.floor(Date.now() / 1000) - 50);
assert.strictEqual(verifyGuestToken(mExpired.token, sec1), null);

// 4. Wrong audience
const mWrongAud = mintGuestToken(sec1, 'gid-node-3', null, 'wrong_audience');
assert.strictEqual(verifyGuestToken(mWrongAud.token, sec1), null);

// 5. Rotation with previous secret
const mPrev = mintGuestToken(sec2, 'gid-rotated-node');
assert.strictEqual(verifyGuestToken(mPrev.token, sec1, sec2), 'gid-rotated-node');
assert.strictEqual(verifyGuestToken(mPrev.token, sec1, null), null);

console.log('NODE.JS TRUSTED GUEST TOKEN VERIFICATION PASSED 100%!');
