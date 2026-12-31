import subprocess
import json
import time

secret = "shared_test_secret_for_interop_98765"
# Python mints token
import test_trusted_identity_logic as py_logic
py_token = py_logic.mint_guest_token(secret, gid="py-minted-gid-777")

# Verify in Node.js
node_code = f"""
const crypto = require('crypto');
const token = '{py_token}';
const secret = '{secret}';

const parts = token.split('.');
const [payloadB64, sigB64] = parts;
const expectedSig = crypto.createHmac('sha256', secret).update(payloadB64).digest('base64url');
const valid = crypto.timingSafeEqual(Buffer.from(sigB64), Buffer.from(expectedSig));
if (!valid) {{
  console.log('FAIL_SIG');
  process.exit(1);
}}
const payload = JSON.parse(Buffer.from(payloadB64, 'base64url').toString('utf-8'));
console.log('NODE_VERIFIED_GID:' + payload.gid);
"""

res = subprocess.run(["node", "-e", node_code], capture_output=True, text=True)
print("Node output:", res.stdout.strip())
assert "NODE_VERIFIED_GID:py-minted-gid-777" in res.stdout, "Interop failed!"
print("INTEROPERABILITY BETWEEN PYTHON & NODE.JS VERIFIED 100%!")
