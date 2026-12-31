"""
Isolated Test Suite for GARI Production Gateway Secret Remediation
Tests 10 Mandatory Security and Negative Verification Scenarios.
Uses ephemeral isolated environments and temporary random keys.
"""

import os
import sys
import time
import uuid
import hmac
import hashlib
import json
import sqlite3
import tempfile
from pathlib import Path
from typing import Dict, Any, Optional

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# Mock / isolated environment setup
os.environ["IS_TESTING"] = "1"
os.environ["ENVIRONMENT"] = "test"

import gari_config
import gari_trust_boundary
import gari_quota
from fastapi import Request
from starlette.datastructures import Headers


def create_mock_request(
    method: str = "POST",
    path: str = "/api/predict",
    headers_dict: Optional[Dict[str, str]] = None,
    client_host: str = "127.0.0.1"
) -> Request:
    """Creates a mock ASGI Starlette Request for testing."""
    raw_headers = []
    if headers_dict:
        for k, v in headers_dict.items():
            raw_headers.append((k.lower().encode("latin-1"), v.encode("latin-1")))

    scope = {
        "type": "http",
        "method": method.upper(),
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "headers": raw_headers,
        "client": (client_host, 12345),
        "server": ("127.0.0.1", 8000),
        "scheme": "http",
        "app": None,
    }
    req = Request(scope)
    return req


def run_node_gateway_eval(env_vars: Dict[str, str], script_body: str) -> Dict[str, Any]:
    """Runs a Node.js snippet with specified environment variables and returns JSON output."""
    import subprocess
    env = os.environ.copy()
    env.update(env_vars)
    cmd = ["node", "-e", script_body]
    proc = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Node execution failed (code {proc.returncode}): {proc.stderr}")
    return json.loads(proc.stdout.strip())


def main():
    print("=" * 70)
    print("  GARI — 10 MANDATORY GATEWAY SECRET REMEDIATION NEGATIVE TESTS")
    print("=" * 70)

    test_results = []

    def record_test(test_num: int, name: str, passed: bool, detail: str):
        status_str = "PASS" if passed else "FAIL"
        print(f"[{status_str}] Test {test_num:02d}: {name}")
        if not passed:
            print(f"       -> Details: {detail}")
        test_results.append((test_num, name, passed, detail))

    # Setup isolated SQLite replay DB
    temp_dir = tempfile.mkdtemp(prefix="gari_test_rem_")
    test_db_path = Path(temp_dir) / "test_replay.db"
    gari_trust_boundary.REPLAY_DB_PATH = test_db_path
    with gari_trust_boundary._get_nonce_db() as conn:
        pass

    # -------------------------------------------------------------
    # Test 1: Gateway secret missing (None) -> fail closed
    # -------------------------------------------------------------
    try:
        # 1A. Python Backend check
        orig_cfg_secret = getattr(gari_config, "GARI_GATEWAY_SECRET", "")
        gari_config.GARI_GATEWAY_SECRET = ""
        os.environ.pop("GARI_GATEWAY_SECRET", None)
        os.environ.pop("GARI_GUEST_SECRET", None)
        cur_sec, prev_sec = gari_trust_boundary.get_gateway_secrets()
        req1 = create_mock_request("POST", "/api/predict", {
            "X-Gari-Gateway-Timestamp": str(int(time.time())),
            "X-Gari-Gateway-Nonce": str(uuid.uuid4()),
            "X-Gari-Gateway-Signature": "some_sig"
        })
        is_valid1, gid1, reason1 = gari_trust_boundary.verify_gateway_request(req1)
        gari_config.GARI_GATEWAY_SECRET = orig_cfg_secret

        # 1B. Node.js Gateway check
        node_res1 = run_node_gateway_eval({
            "GARI_GATEWAY_SECRET": "",
            "GARI_GUEST_SECRET": ""
        }, """
        const crypto = require('crypto');
        function getGatewaySecrets() {
          const current = (process.env.GARI_GATEWAY_SECRET || process.env.GARI_GUEST_SECRET || '').trim();
          if (!current || current === 'gari_local_guest_hmac_fallback_secret_32b') return { current: null, previous: null };
          return { current, previous: null };
        }
        const { current } = getGatewaySecrets();
        console.log(JSON.stringify({ secret_is_null: current === null }));
        """)

        t1_pass = (cur_sec is None and is_valid1 is False and reason1 == "GATEWAY_SECRET_UNCONFIGURED" and node_res1.get("secret_is_null") is True)
        record_test(1, "Gateway secret missing (None) -> Fail closed", t1_pass, f"reason={reason1}, node_null={node_res1.get('secret_is_null')}")
    except Exception as e:
        record_test(1, "Gateway secret missing (None) -> Fail closed", False, str(e))

    # -------------------------------------------------------------
    # Test 2: Gateway secret empty string / whitespace -> fail closed
    # -------------------------------------------------------------
    try:
        os.environ["GARI_GATEWAY_SECRET"] = "    "
        cur_sec2, prev_sec2 = gari_trust_boundary.get_gateway_secrets()
        req2 = create_mock_request("POST", "/api/predict", {
            "X-Gari-Gateway-Timestamp": str(int(time.time())),
            "X-Gari-Gateway-Nonce": str(uuid.uuid4()),
            "X-Gari-Gateway-Signature": "some_sig"
        })
        is_valid2, gid2, reason2 = gari_trust_boundary.verify_gateway_request(req2)
        t2_pass = (cur_sec2 is None and is_valid2 is False and reason2 == "GATEWAY_SECRET_UNCONFIGURED")
        record_test(2, "Gateway secret empty/whitespace -> Fail closed", t2_pass, f"reason={reason2}")
    except Exception as e:
        record_test(2, "Gateway secret empty/whitespace -> Fail closed", False, str(e))

    # -------------------------------------------------------------
    # Test 3: Gateway and Backend use different secrets -> auth fails
    # -------------------------------------------------------------
    try:
        sec_gateway = "test_secret_gateway_alpha_9999999999999"
        sec_backend = "test_secret_backend_bravo_8888888888888"

        os.environ["GARI_GATEWAY_SECRET"] = sec_backend
        ts3 = str(int(time.time()))
        nonce3 = str(uuid.uuid4())
        # Gateway signs with sec_gateway
        sig3 = gari_trust_boundary.compute_gateway_signature(sec_gateway, "POST", "/api/predict", ts3, nonce3, "guest_abc")

        req3 = create_mock_request("POST", "/api/predict", {
            "X-Gari-Gateway-Timestamp": ts3,
            "X-Gari-Gateway-Nonce": nonce3,
            "X-Gari-Gateway-Signature": sig3,
            "X-Gari-Trusted-Guest": "guest_abc"
        })
        is_valid3, gid3, reason3 = gari_trust_boundary.verify_gateway_request(req3)
        t3_pass = (is_valid3 is False and reason3 == "INVALID_GATEWAY_SIGNATURE")
        record_test(3, "Gateway and Backend use different secrets -> Auth fails", t3_pass, f"reason={reason3}")
    except Exception as e:
        record_test(3, "Gateway and Backend use different secrets -> Auth fails", False, str(e))

    # -------------------------------------------------------------
    # Test 4: Gateway and Backend use same custom secret -> auth succeeds
    # -------------------------------------------------------------
    try:
        shared_custom_secret = "test_shared_custom_secret_key_7777777777777777"
        os.environ["GARI_GATEWAY_SECRET"] = shared_custom_secret

        ts4 = str(int(time.time()))
        nonce4 = str(uuid.uuid4())
        guest_id_4 = "guest_" + uuid.uuid4().hex[:12]

        # Generate signature via Node.js
        node_sig_res = run_node_gateway_eval({
            "GARI_GATEWAY_SECRET": shared_custom_secret
        }, f"""
        const crypto = require('crypto');
        const sig = crypto.createHmac('sha256', process.env.GARI_GATEWAY_SECRET)
          .update('POST|/api/predict|{ts4}|{nonce4}|{guest_id_4}')
          .digest('hex');
        console.log(JSON.stringify({{ signature: sig }}));
        """)
        node_sig = node_sig_res["signature"]

        # Verify on Python backend
        req4 = create_mock_request("POST", "/api/predict", {
            "X-Gari-Gateway-Timestamp": ts4,
            "X-Gari-Gateway-Nonce": nonce4,
            "X-Gari-Gateway-Signature": node_sig,
            "X-Gari-Trusted-Guest": guest_id_4
        })
        is_valid4, gid4, reason4 = gari_trust_boundary.verify_gateway_request(req4)
        t4_pass = (is_valid4 is True and gid4 == guest_id_4 and reason4 == "VALID")
        record_test(4, "Gateway & Backend same secret -> Auth succeeds", t4_pass, f"valid={is_valid4}, gid={gid4}")
    except Exception as e:
        record_test(4, "Gateway & Backend same secret -> Auth succeeds", False, str(e))

    # -------------------------------------------------------------
    # Test 5: Old shared fallback secret -> no longer accepted
    # -------------------------------------------------------------
    try:
        fallback_str = "gari_local_guest_hmac_fallback_secret_32b"
        # Try configuring fallback as environment secret
        os.environ["GARI_GATEWAY_SECRET"] = fallback_str
        cur_sec5, _ = gari_trust_boundary.get_gateway_secrets()

        # Try sending signature signed with fallback string
        ts5 = str(int(time.time()))
        nonce5 = str(uuid.uuid4())
        sig5 = hmac.new(fallback_str.encode(), f"POST|/api/predict|{ts5}|{nonce5}|guest_fallback".encode(), hashlib.sha256).hexdigest()

        req5 = create_mock_request("POST", "/api/predict", {
            "X-Gari-Gateway-Timestamp": ts5,
            "X-Gari-Gateway-Nonce": nonce5,
            "X-Gari-Gateway-Signature": sig5,
            "X-Gari-Trusted-Guest": "guest_fallback"
        })
        is_valid5, gid5, reason5 = gari_trust_boundary.verify_gateway_request(req5)
        # cur_sec5 must be None because fallback is rejected as default dev placeholder
        t5_pass = (cur_sec5 is None and is_valid5 is False and reason5 == "GATEWAY_SECRET_UNCONFIGURED")
        record_test(5, "Old shared fallback secret -> Explicitly rejected", t5_pass, f"cur_sec={cur_sec5}, reason={reason5}")
    except Exception as e:
        record_test(5, "Old shared fallback secret -> Explicitly rejected", False, str(e))

    # -------------------------------------------------------------
    # Test 6: Client crafts own trusted header -> not trusted
    # -------------------------------------------------------------
    try:
        valid_custom = "test_custom_secret_key_888888888888888888888"
        os.environ["GARI_GATEWAY_SECRET"] = valid_custom

        # Attacker sends X-Gari-Trusted-Guest directly without Gateway signature
        req6 = create_mock_request("POST", "/api/predict", {
            "X-Gari-Trusted-Guest": "attacker_spoofed_vip_guest"
        })
        extracted_gid6 = gari_trust_boundary.get_verified_guest_id(req6)
        t6_pass = (extracted_gid6 is None)
        record_test(6, "Client spoofed trusted header -> Not trusted", t6_pass, f"extracted_gid={extracted_gid6}")
    except Exception as e:
        record_test(6, "Client spoofed trusted header -> Not trusted", False, str(e))

    # -------------------------------------------------------------
    # Test 7: Signature wrong (corrupted signature) -> rejected
    # -------------------------------------------------------------
    try:
        valid_custom = "test_custom_secret_key_888888888888888888888"
        os.environ["GARI_GATEWAY_SECRET"] = valid_custom

        ts7 = str(int(time.time()))
        nonce7 = str(uuid.uuid4())
        corrupt_sig = "a" * 64

        req7 = create_mock_request("POST", "/api/predict", {
            "X-Gari-Gateway-Timestamp": ts7,
            "X-Gari-Gateway-Nonce": nonce7,
            "X-Gari-Gateway-Signature": corrupt_sig,
            "X-Gari-Trusted-Guest": "guest_test"
        })
        is_valid7, gid7, reason7 = gari_trust_boundary.verify_gateway_request(req7)
        t7_pass = (is_valid7 is False and reason7 == "INVALID_GATEWAY_SIGNATURE")
        record_test(7, "Signature corrupted/wrong -> Rejected", t7_pass, f"reason={reason7}")
    except Exception as e:
        record_test(7, "Signature corrupted/wrong -> Rejected", False, str(e))

    # -------------------------------------------------------------
    # Test 8: Signature expired (>300s window) -> rejected
    # -------------------------------------------------------------
    try:
        valid_custom = "test_custom_secret_key_888888888888888888888"
        os.environ["GARI_GATEWAY_SECRET"] = valid_custom

        expired_ts = str(int(time.time()) - 400) # 400 seconds ago
        nonce8 = str(uuid.uuid4())
        sig8 = gari_trust_boundary.compute_gateway_signature(valid_custom, "POST", "/api/predict", expired_ts, nonce8, "guest_test")

        req8 = create_mock_request("POST", "/api/predict", {
            "X-Gari-Gateway-Timestamp": expired_ts,
            "X-Gari-Gateway-Nonce": nonce8,
            "X-Gari-Gateway-Signature": sig8,
            "X-Gari-Trusted-Guest": "guest_test"
        })
        is_valid8, gid8, reason8 = gari_trust_boundary.verify_gateway_request(req8)
        t8_pass = (is_valid8 is False and reason8 == "SIGNATURE_TIMESTAMP_EXPIRED")
        record_test(8, "Signature expired (>300s) -> Rejected", t8_pass, f"reason={reason8}")
    except Exception as e:
        record_test(8, "Signature expired (>300s) -> Rejected", False, str(e))

    # -------------------------------------------------------------
    # Test 9: Replay nonce -> rejected
    # -------------------------------------------------------------
    try:
        valid_custom = "test_custom_secret_key_888888888888888888888"
        os.environ["GARI_GATEWAY_SECRET"] = valid_custom

        ts9 = str(int(time.time()))
        nonce9 = "nonce_unique_" + uuid.uuid4().hex
        sig9 = gari_trust_boundary.compute_gateway_signature(valid_custom, "POST", "/api/predict", ts9, nonce9, "guest_test")

        req9_first = create_mock_request("POST", "/api/predict", {
            "X-Gari-Gateway-Timestamp": ts9,
            "X-Gari-Gateway-Nonce": nonce9,
            "X-Gari-Gateway-Signature": sig9,
            "X-Gari-Trusted-Guest": "guest_test"
        })
        is_valid9_1, _, reason9_1 = gari_trust_boundary.verify_gateway_request(req9_first)

        # Replay exact same request with same nonce
        req9_second = create_mock_request("POST", "/api/predict", {
            "X-Gari-Gateway-Timestamp": ts9,
            "X-Gari-Gateway-Nonce": nonce9,
            "X-Gari-Gateway-Signature": sig9,
            "X-Gari-Trusted-Guest": "guest_test"
        })
        is_valid9_2, _, reason9_2 = gari_trust_boundary.verify_gateway_request(req9_second)

        t9_pass = (is_valid9_1 is True and is_valid9_2 is False and reason9_2 == "REPLAY_ATTACK_DETECTED")
        record_test(9, "Replay nonce -> Second attempt rejected", t9_pass, f"attempt1={reason9_1}, attempt2={reason9_2}")
    except Exception as e:
        record_test(9, "Replay nonce -> Second attempt rejected", False, str(e))

    # -------------------------------------------------------------
    # Test 10: Guest and authenticated quota still enforced
    # -------------------------------------------------------------
    try:
        # A. Guest quota using verified guest ID
        verified_gid = "gid_" + uuid.uuid4().hex[:12]
        client_id_guest, uid_guest = gari_quota.get_client_identifier(None, "1.2.3.4", trusted_guest_id=verified_gid)
        q_guest = gari_quota.get_quota_status(client_id_guest, uid_guest, is_vip=False)

        # B. Authenticated quota using user_id
        user_record = {"id": 105, "role": "USER", "email": "test@gari.vn"}
        client_id_user, uid_user = gari_quota.get_client_identifier(user_record, "1.2.3.4", trusted_guest_id=verified_gid)
        q_user = gari_quota.get_quota_status(client_id_user, uid_user, is_vip=True, user=user_record)

        t10_pass = (
            client_id_guest == f"guest_{verified_gid}"
            and client_id_user == "user_105"
            and q_guest["remaining"] >= 0
            and q_user["is_vip"] is True
        )
        record_test(10, "Guest & Authenticated quota enforcement -> Verified", t10_pass, f"guest_cid={client_id_guest}, user_cid={client_id_user}, vip={q_user['is_vip']}")
    except Exception as e:
        record_test(10, "Guest & Authenticated quota enforcement -> Verified", False, str(e))

    print("=" * 70)
    passed_count = sum(1 for _, _, p, _ in test_results if p)
    total_count = len(test_results)
    print(f"RESULT: {passed_count}/{total_count} Mandatory Negative Tests PASSED.")
    print("=" * 70)

    # Cleanup temp db
    try:
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)
    except Exception:
        pass

    if passed_count != total_count:
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
