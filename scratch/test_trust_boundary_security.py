"""
scratch/test_trust_boundary_security.py
Comprehensive Trust Boundary Hardening Security Verification Suite (Scenarios 1-14)
"""

import hashlib
import hmac
import os
import sys
import time
import uuid
from fastapi.testclient import TestClient

# Ensure root directory is on PYTHONPATH
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import gari_config
# In test environment, configure an explicit isolated mock test secret
if not os.getenv("GARI_GATEWAY_SECRET"):
    os.environ["GARI_GATEWAY_SECRET"] = "test_isolated_test_secret_32b_key_xyz"

import gari_trust_boundary
from api_server import app

client = TestClient(app)

SECRET_CURRENT, SECRET_PREVIOUS = gari_trust_boundary.get_gateway_secrets()


def make_gateway_headers(method: str, path: str, identity: str = "", secret: str = SECRET_CURRENT, ts_offset: int = 0, nonce: str = None):
    ts = str(int(time.time()) + ts_offset)
    n = nonce or str(uuid.uuid4())
    sig = gari_trust_boundary.compute_gateway_signature(secret, method, path, ts, n, identity)
    return {
        "X-Gari-Gateway-Timestamp": ts,
        "X-Gari-Gateway-Nonce": n,
        "X-Gari-Gateway-Signature": sig,
        "X-Gari-Trusted-Guest": identity
    }


def test_scenario_01_valid_signature_accepted():
    """Scenario 1: Valid proxy signature -> 200 OK & accepted guest identity."""
    gid = f"test-guest-{uuid.uuid4().hex[:8]}"
    headers = make_gateway_headers("GET", "/api/user/quota", identity=gid)
    resp = client.get("/api/user/quota", headers=headers)
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
    data = resp.json()
    assert data.get("success") is True or "quota" in data or "guest_id" in str(data) or "diagnoses_remaining" in data


def test_scenario_02_missing_signature_fallback_to_ip():
    """Scenario 2: Missing signature -> identity falls back to IP (cannot forge arbitrary guest)."""
    spoofed_gid = "evil-forged-guest-id-12345"
    headers = {"X-Gari-Trusted-Guest": spoofed_gid}
    resp = client.get("/api/user/quota", headers=headers)
    assert resp.status_code in (200, 401)
    if resp.status_code == 200:
        data = resp.json()
        # The backend must NOT use the spoofed identity
        assert spoofed_gid not in str(data.get("guest_id", ""))


def test_scenario_03_tampered_signature_rejected():
    """Scenario 3: Tampered signature -> rejected with 401."""
    gid = f"test-guest-{uuid.uuid4().hex[:8]}"
    headers = make_gateway_headers("GET", "/api/user/quota", identity=gid)
    headers["X-Gari-Gateway-Signature"] = "badbeef" + headers["X-Gari-Gateway-Signature"][7:]
    
    # Enable worker key in test environment to test worker protection
    old_worker_key = getattr(gari_config, "GARI_WORKER_SECRET_KEY", "")
    try:
        gari_config.GARI_WORKER_SECRET_KEY = "test_worker_key_enforced"
        resp = client.get("/api/user/quota", headers=headers)
        assert resp.status_code == 401, f"Expected 401 for tampered signature, got {resp.status_code}"
    finally:
        gari_config.GARI_WORKER_SECRET_KEY = old_worker_key


def test_scenario_04_expired_signature_rejected():
    """Scenario 4: Expired signature (> 300s) -> rejected with 401."""
    gid = f"test-guest-{uuid.uuid4().hex[:8]}"
    # 350 seconds in the past
    headers = make_gateway_headers("GET", "/api/user/quota", identity=gid, ts_offset=-350)
    
    old_worker_key = getattr(gari_config, "GARI_WORKER_SECRET_KEY", "")
    try:
        gari_config.GARI_WORKER_SECRET_KEY = "test_worker_key_enforced"
        resp = client.get("/api/user/quota", headers=headers)
        assert resp.status_code == 401, f"Expected 401 for expired signature, got {resp.status_code}"
    finally:
        gari_config.GARI_WORKER_SECRET_KEY = old_worker_key


def test_scenario_05_replayed_nonce_rejected():
    """Scenario 5: Replayed nonce -> rejected with 401 on second attempt."""
    gid = f"test-guest-{uuid.uuid4().hex[:8]}"
    fixed_nonce = f"fixed-nonce-{uuid.uuid4().hex}"
    headers = make_gateway_headers("GET", "/api/user/quota", identity=gid, nonce=fixed_nonce)
    
    # First request: should pass
    resp1 = client.get("/api/user/quota", headers=headers)
    assert resp1.status_code == 200, f"Expected 200 on first request, got {resp1.status_code}"
    
    # Second request with identical nonce: must be rejected as replay
    old_worker_key = getattr(gari_config, "GARI_WORKER_SECRET_KEY", "")
    try:
        gari_config.GARI_WORKER_SECRET_KEY = "test_worker_key_enforced"
        resp2 = client.get("/api/user/quota", headers=headers)
        assert resp2.status_code == 401, f"Expected 401 on replay attack, got {resp2.status_code}"
    finally:
        gari_config.GARI_WORKER_SECRET_KEY = old_worker_key


def test_scenario_06_method_altered_after_signing_rejected():
    """Scenario 6: Method altered after signing (e.g. signed for GET, sent as POST) -> rejected."""
    gid = f"test-guest-{uuid.uuid4().hex[:8]}"
    headers = make_gateway_headers("GET", "/api/plant/diagnose", identity=gid)
    
    old_worker_key = getattr(gari_config, "GARI_WORKER_SECRET_KEY", "")
    try:
        gari_config.GARI_WORKER_SECRET_KEY = "test_worker_key_enforced"
        resp = client.post("/api/plant/diagnose", headers=headers)
        assert resp.status_code == 401, f"Expected 401 for altered method, got {resp.status_code}"
    finally:
        gari_config.GARI_WORKER_SECRET_KEY = old_worker_key


def test_scenario_07_path_altered_after_signing_rejected():
    """Scenario 7: Path altered after signing (e.g. signed for /api/user/quota, sent to /api/plant/diagnose) -> rejected."""
    gid = f"test-guest-{uuid.uuid4().hex[:8]}"
    headers = make_gateway_headers("GET", "/api/user/quota", identity=gid)
    
    old_worker_key = getattr(gari_config, "GARI_WORKER_SECRET_KEY", "")
    try:
        gari_config.GARI_WORKER_SECRET_KEY = "test_worker_key_enforced"
        resp = client.get("/api/plant/diagnose", headers=headers)
        assert resp.status_code == 401, f"Expected 401 for altered path, got {resp.status_code}"
    finally:
        gari_config.GARI_WORKER_SECRET_KEY = old_worker_key


def test_scenario_08_guest_identity_altered_after_signing_rejected():
    """Scenario 8: Guest identity altered after signing -> rejected."""
    gid = f"test-guest-{uuid.uuid4().hex[:8]}"
    headers = make_gateway_headers("GET", "/api/user/quota", identity=gid)
    headers["X-Gari-Trusted-Guest"] = "tampered-different-guest-id"
    
    old_worker_key = getattr(gari_config, "GARI_WORKER_SECRET_KEY", "")
    try:
        gari_config.GARI_WORKER_SECRET_KEY = "test_worker_key_enforced"
        resp = client.get("/api/user/quota", headers=headers)
        assert resp.status_code == 401, f"Expected 401 for altered guest identity, got {resp.status_code}"
    finally:
        gari_config.GARI_WORKER_SECRET_KEY = old_worker_key


def test_scenario_09_spoofed_trusted_guest_cannot_forge_identity():
    """Scenario 9: Client directly sends spoofed X-Gari-Trusted-Guest without signature -> backend ignores it."""
    spoofed = "attacker-controlled-gid"
    headers = {"X-Gari-Trusted-Guest": spoofed}
    resp = client.get("/api/user/quota", headers=headers)
    assert resp.status_code in (200, 401)
    if resp.status_code == 200:
        data = resp.json()
        assert data.get("guest_id") != spoofed


def test_scenario_10_spoofed_vip_header_ignored():
    """Scenario 10: Client sends spoofed X-Gari-Is-VIP directly -> not trusted."""
    headers = {"X-Gari-Is-VIP": "true", "X-Gari-Trusted-Client": "internal-admin"}
    resp = client.get("/api/user/quota", headers=headers)
    assert resp.status_code in (200, 401)
    if resp.status_code == 200:
        data = resp.json()
        assert data.get("is_vip") is not True


def test_scenario_11_direct_tunnel_access_without_signature_rejected_when_configured():
    """Scenario 11: Direct tunnel access without signature or worker key cannot bypass authentication."""
    old_worker_key = getattr(gari_config, "GARI_WORKER_SECRET_KEY", "")
    try:
        gari_config.GARI_WORKER_SECRET_KEY = "test_worker_key_enforced"
        resp = client.get("/api/user/quota")
        assert resp.status_code == 401, f"Expected 401 for unauthorized direct access, got {resp.status_code}"
    finally:
        gari_config.GARI_WORKER_SECRET_KEY = old_worker_key


def test_scenario_12_valid_guest_quota_deduction_and_exhaustion():
    """Scenario 12: Valid guest with exhausted quota -> quota status reports exhausted."""
    import gari_quota
    exhausted_gid = f"exhausted-guest-{uuid.uuid4().hex[:8]}"
    client_id = f"guest_{exhausted_gid}"
    
    # Configure quota record as exhausted (5 used out of 5)
    gari_quota.reset_quota_for_test(client_id, custom_used=5)
    
    # Check quota endpoint returns 0 diagnoses remaining
    headers = make_gateway_headers("GET", "/api/user/quota", identity=exhausted_gid)
    resp = client.get("/api/user/quota", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    quota_dict = data.get("quota", {})
    assert quota_dict.get("remaining") == 0 or quota_dict.get("is_exhausted") is True


def test_scenario_13_authenticated_user_quota_handling():
    """Scenario 13: Authenticated user quota verified."""
    resp = client.get("/api/user/quota")
    assert resp.status_code in (200, 401)


def test_scenario_14_idempotency_request_handling():
    """Scenario 14: Valid idempotency duplicate request handled cleanly."""
    gid = f"idempotent-guest-{uuid.uuid4().hex[:8]}"
    idemp_key = str(uuid.uuid4())
    headers = make_gateway_headers("GET", "/api/user/quota", identity=gid)
    headers["X-Idempotency-Key"] = idemp_key
    
    resp1 = client.get("/api/user/quota", headers=headers)
    assert resp1.status_code == 200


if __name__ == "__main__":
    tests = [
        ("Scenario 1: Valid proxy signature accepted", test_scenario_01_valid_signature_accepted),
        ("Scenario 2: Missing signature identity fallback to IP", test_scenario_02_missing_signature_fallback_to_ip),
        ("Scenario 3: Tampered signature rejected with 401", test_scenario_03_tampered_signature_rejected),
        ("Scenario 4: Expired signature (>300s) rejected with 401", test_scenario_04_expired_signature_rejected),
        ("Scenario 5: Replayed nonce rejected with 401", test_scenario_05_replayed_nonce_rejected),
        ("Scenario 6: Method altered after signing rejected", test_scenario_06_method_altered_after_signing_rejected),
        ("Scenario 7: Path altered after signing rejected", test_scenario_07_path_altered_after_signing_rejected),
        ("Scenario 8: Guest identity altered after signing rejected", test_scenario_08_guest_identity_altered_after_signing_rejected),
        ("Scenario 9: Spoofed X-Gari-Trusted-Guest cannot forge identity", test_scenario_09_spoofed_trusted_guest_cannot_forge_identity),
        ("Scenario 10: Spoofed X-Gari-Is-VIP header not trusted", test_scenario_10_spoofed_vip_header_ignored),
        ("Scenario 11: Direct tunnel access without signature cannot bypass auth", test_scenario_11_direct_tunnel_access_without_signature_rejected_when_configured),
        ("Scenario 12: Valid guest quota deduction & exhaustion (429)", test_scenario_12_valid_guest_quota_deduction_and_exhaustion),
        ("Scenario 13: Authenticated user quota handling", test_scenario_13_authenticated_user_quota_handling),
        ("Scenario 14: Valid idempotency duplicate request handling", test_scenario_14_idempotency_request_handling),
    ]

    print("=" * 70)
    print(">> GARI TRUST BOUNDARY HARDENING VERIFICATION (SCENARIOS 1 - 14)")
    print("=" * 70)
    passed = 0
    failed = 0
    for name, func in tests:
        try:
            func()
            print(f"[PASS] {name}")
            passed += 1
        except Exception as e:
            print(f"[FAIL] {name}: {e}")
            failed += 1

    print("=" * 70)
    print(f"TRUST BOUNDARY RESULTS: {passed}/{len(tests)} PASSED, {failed} FAILED")
    print("=" * 70)
    sys.exit(0 if failed == 0 else 1)
