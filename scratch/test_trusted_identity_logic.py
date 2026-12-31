import hmac
import hashlib
import json
import base64
import time
import uuid

def b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode('utf-8').rstrip('=')

def b64url_decode(s: str) -> bytes:
    padding = 4 - (len(s) % 4)
    if padding and padding < 4:
        s += '=' * padding
    return base64.urlsafe_b64decode(s)

def mint_guest_token(secret: str, gid: str = None, iat: int = None, exp: int = None, purpose: str = "gari_guest_identity", audience: str = "gari_api") -> str:
    now = int(time.time())
    payload = {
        "gid": gid or str(uuid.uuid4()),
        "iat": iat if iat is not None else now,
        "exp": exp if exp is not None else now + 86400,
        "purpose": purpose,
        "audience": audience
    }
    payload_b64 = b64url_encode(json.dumps(payload, separators=(',', ':')).encode('utf-8'))
    sig = hmac.new(secret.encode('utf-8'), payload_b64.encode('utf-8'), hashlib.sha256).digest()
    sig_b64 = b64url_encode(sig)
    return f"{payload_b64}.{sig_b64}"

def verify_guest_token(token: str, current_secret: str, previous_secret: str = None) -> str:
    if not token or '.' not in token:
        return None
    parts = token.split('.')
    if len(parts) != 2:
        return None
    payload_b64, sig_b64 = parts
    
    # Check current secret
    expected_sig = hmac.new(current_secret.encode('utf-8'), payload_b64.encode('utf-8'), hashlib.sha256).digest()
    valid = hmac.compare_digest(b64url_encode(expected_sig), sig_b64)
    
    if not valid and previous_secret:
        expected_sig_prev = hmac.new(previous_secret.encode('utf-8'), payload_b64.encode('utf-8'), hashlib.sha256).digest()
        valid = hmac.compare_digest(b64url_encode(expected_sig_prev), sig_b64)
        
    if not valid:
        return None
        
    try:
        raw_json = b64url_decode(payload_b64).decode('utf-8')
        payload = json.loads(raw_json)
        now = int(time.time())
        if payload.get("purpose") != "gari_guest_identity":
            return None
        if payload.get("audience") != "gari_api":
            return None
        if not isinstance(payload.get("exp"), (int, float)) or payload.get("exp") <= now:
            return None
        gid = str(payload.get("gid", "")).strip()
        if not gid or len(gid) > 64:
            return None
        return gid
    except Exception:
        return None

# Self-tests
sec_current = "secret_key_2026_current"
sec_prev = "secret_key_2026_previous"
sec_wrong = "wrong_secret_key"

# 1. Valid token
t1 = mint_guest_token(sec_current, gid="guest-uuid-12345")
assert verify_guest_token(t1, sec_current) == "guest-uuid-12345", "T1 Failed"

# 2. Tampered signature
parts = t1.split('.')
t2_tampered = f"{parts[0]}.wrongsignature123"
assert verify_guest_token(t2_tampered, sec_current) is None, "T2 Failed"

# 3. Expired token
t3_expired = mint_guest_token(sec_current, exp=int(time.time()) - 100)
assert verify_guest_token(t3_expired, sec_current) is None, "T3 Failed"

# 4. Wrong audience
t4_wrong_aud = mint_guest_token(sec_current, audience="wrong_aud")
assert verify_guest_token(t4_wrong_aud, sec_current) is None, "T4 Failed"

# 5. Wrong purpose
t5_wrong_purp = mint_guest_token(sec_current, purpose="login_session")
assert verify_guest_token(t5_wrong_purp, sec_current) is None, "T5 Failed"

# 6. Secret rotation: token signed with previous secret
t6_prev = mint_guest_token(sec_prev, gid="guest-uuid-rotated")
assert verify_guest_token(t6_prev, sec_current, previous_secret=sec_prev) == "guest-uuid-rotated", "T6 Failed"
assert verify_guest_token(t6_prev, sec_current) is None, "T6.1 Failed (without previous secret)"

print("ALL STANDALONE TOKEN TESTS PASSED!")
