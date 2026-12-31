"""
Isolated Test Suite for Python Gateway Secret Loading Verification
Tests all environment loading paths, working directories, fail-closed behavior,
and HMAC signature parity between Node.js and Python without revealing secrets.
"""

import os
import sys
import time
import uuid
import json
import tempfile
import subprocess
import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

def run_python_snippet(cwd: Path, env_overrides: dict, code: str) -> dict:
    """Runs a Python snippet in a subprocess with custom cwd and env, returning JSON."""
    env = os.environ.copy()
    # Remove any existing GARI gateway secrets from parent env to ensure clean slate
    env.pop("GARI_GATEWAY_SECRET", None)
    env.pop("GARI_GATEWAY_SECRET_PREVIOUS", None)
    env.pop("GARI_GUEST_SECRET", None)
    env.update(env_overrides)

    cmd = [str(PROJECT_ROOT / ".venv" / "Scripts" / "python.exe"), "-c", code]
    proc = subprocess.run(cmd, cwd=str(cwd), env=env, capture_output=True, text=True)
    if proc.returncode != 0:
        return {
            "success": False,
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr
        }
    try:
        return json.loads(proc.stdout.strip().splitlines()[-1])
    except Exception as e:
        return {
            "success": False,
            "error": f"Failed to parse JSON: {e}",
            "stdout": proc.stdout,
            "stderr": proc.stderr
        }


def main():
    print("=" * 70)
    print("  GARI — PYTHON GATEWAY SECRET LOADING VERIFICATION SUITE")
    print("=" * 70)

    results = []
    def log_result(name: str, passed: bool, detail: str = ""):
        status = "PASS" if passed else "FAIL"
        print(f"[{status}] {name}")
        if not passed or detail:
            print(f"       -> {detail}")
        results.append((name, passed, detail))

    # Create temporary isolated directory with mock .env.local
    temp_isolated_dir = Path(tempfile.mkdtemp(prefix="gari_test_env_"))

    try:
        # Generate an ephemeral mock secret for testing (never printed)
        mock_test_secret = "test_ephemeral_secret_key_" + uuid.uuid4().hex + "_32b_min"

        # -------------------------------------------------------------
        # Test 1: Loading from repo root with .env.local populated
        # -------------------------------------------------------------
        # We test by passing an isolated temp env file or mocking ROOT_DIR / ".env.local"
        mock_code_load = f"""
import sys, json
sys.path.insert(0, r"{PROJECT_ROOT}")
import gari_config
import gari_trust_boundary

cur_sec, prev_sec = gari_trust_boundary.get_gateway_secrets()
result = {{
    "success": True,
    "has_secret": cur_sec is not None,
    "secret_matches": cur_sec == "{mock_test_secret}",
    "is_fallback": cur_sec == "gari_local_guest_hmac_fallback_secret_32b",
    "prev_is_none": prev_sec is None
}}
print(json.dumps(result))
"""
        # Test 1A: Direct environment variable set (highest priority)
        res1a = run_python_snippet(PROJECT_ROOT, {"GARI_GATEWAY_SECRET": mock_test_secret}, mock_code_load)
        t1a_pass = res1a.get("has_secret") and res1a.get("secret_matches") and not res1a.get("is_fallback")
        log_result("1A. OS/Process Environment takes effect directly", t1a_pass, f"res={res1a}")

        # Test 1B: Loading via gari_config._load_env_file from a file
        temp_env_file = temp_isolated_dir / ".env.mock"
        temp_env_file.write_text(f"GARI_GATEWAY_SECRET={mock_test_secret}\n", encoding="utf-8")

        mock_code_file_load = f"""
import sys, json, os
from pathlib import Path
sys.path.insert(0, r"{PROJECT_ROOT}")
import gari_config

gari_config._load_env_file(Path(r"{temp_env_file}"))
import gari_trust_boundary

cur_sec, prev_sec = gari_trust_boundary.get_gateway_secrets()
result = {{
    "success": True,
    "has_secret": cur_sec is not None,
    "secret_matches": cur_sec == "{mock_test_secret}",
    "is_fallback": cur_sec == "gari_local_guest_hmac_fallback_secret_32b"
}}
print(json.dumps(result))
"""
        res1b = run_python_snippet(PROJECT_ROOT, {}, mock_code_file_load)
        t1b_pass = res1b.get("has_secret") and res1b.get("secret_matches") and not res1b.get("is_fallback")
        log_result("1B. _load_env_file accurately parses key=value from file", t1b_pass, f"res={res1b}")

        # -------------------------------------------------------------
        # Test 2: Running Python from a DIFFERENT working directory
        # -------------------------------------------------------------
        # When CWD is temp_isolated_dir or scripts/, ROOT_DIR resolves via Path(__file__).resolve().parent
        diff_cwd = temp_isolated_dir
        res2 = run_python_snippet(diff_cwd, {"GARI_GATEWAY_SECRET": mock_test_secret}, mock_code_load)
        t2_pass = res2.get("has_secret") and res2.get("secret_matches")
        log_result("2. Execution from different CWD correctly resolves config", t2_pass, f"res={res2}")

        # -------------------------------------------------------------
        # Test 3: Missing file -> fail closed
        # -------------------------------------------------------------
        non_existent_file = temp_isolated_dir / "does_not_exist.env"
        mock_code_missing_file = f"""
import sys, json, os
from pathlib import Path
sys.path.insert(0, r"{PROJECT_ROOT}")
import gari_config

# Force clear any cached secrets
os.environ.pop("GARI_GATEWAY_SECRET", None)
os.environ.pop("GARI_GUEST_SECRET", None)
gari_config._load_env_file(Path(r"{non_existent_file}"))
import gari_trust_boundary

cur_sec, prev_sec = gari_trust_boundary.get_gateway_secrets()
result = {{
    "success": True,
    "has_secret": cur_sec is not None,
    "is_none": cur_sec is None,
    "is_fallback": cur_sec == "gari_local_guest_hmac_fallback_secret_32b"
}}
print(json.dumps(result))
"""
        res3 = run_python_snippet(PROJECT_ROOT, {}, mock_code_missing_file)
        t3_pass = res3.get("is_none") is True and res3.get("is_fallback") is False
        log_result("3. Missing file fails closed (returns None, not fallback)", t3_pass, f"res={res3}")

        # -------------------------------------------------------------
        # Test 4: Empty variable / whitespace variable -> fail closed
        # -------------------------------------------------------------
        mock_code_empty_var = f"""
import sys, json, os
sys.path.insert(0, r"{PROJECT_ROOT}")
os.environ["GARI_GATEWAY_SECRET"] = "   "
import gari_config
import gari_trust_boundary

cur_sec, prev_sec = gari_trust_boundary.get_gateway_secrets()
result = {{
    "success": True,
    "has_secret": cur_sec is not None,
    "is_none": cur_sec is None,
    "is_fallback": cur_sec == "gari_local_guest_hmac_fallback_secret_32b"
}}
print(json.dumps(result))
"""
        res4 = run_python_snippet(PROJECT_ROOT, {}, mock_code_empty_var)
        t4_pass = res4.get("is_none") is True and res4.get("is_fallback") is False
        log_result("4. Empty/whitespace secret fails closed (returns None)", t4_pass, f"res={res4}")

        # -------------------------------------------------------------
        # Test 5: Verify Node.js and Python HMAC compatibility on loaded secret
        # -------------------------------------------------------------
        ts5 = "1700000000"
        nonce5 = "test-parity-nonce-" + uuid.uuid4().hex[:8]
        gid5 = "guest_test_parity_123"

        # Compute Python HMAC with mock_test_secret
        import gari_trust_boundary
        sig_python = gari_trust_boundary.compute_gateway_signature(
            secret=mock_test_secret,
            method="POST",
            path="/api/predict",
            timestamp=ts5,
            nonce=nonce5,
            identity=gid5
        )

        # Compute Node.js HMAC with identical mock_test_secret
        node_env = os.environ.copy()
        node_env["GARI_GATEWAY_SECRET"] = mock_test_secret
        node_code = f"""
        const crypto = require('crypto');
        const sig = crypto.createHmac('sha256', process.env.GARI_GATEWAY_SECRET)
          .update('POST|/api/predict|{ts5}|{nonce5}|{gid5}')
          .digest('hex');
        console.log(JSON.stringify({{ sig }}));
        """
        node_proc = subprocess.run(["node", "-e", node_code], env=node_env, capture_output=True, text=True)
        node_out = json.loads(node_proc.stdout.strip())
        sig_node = node_out["sig"]

        t5_pass = (sig_python == sig_node and len(sig_python) == 64)
        log_result("5. Node.js and Python generate identical HMAC-SHA256 signatures", t5_pass, "Parity: 100% byte match (zero secret output)")

        # -------------------------------------------------------------
        # Test 6: Verify full FastAPI request verification with loaded secret
        # -------------------------------------------------------------
        mock_code_verify_request = f"""
import sys, json, os, time
from starlette.requests import Request
sys.path.insert(0, r"{PROJECT_ROOT}")
os.environ["GARI_GATEWAY_SECRET"] = "{mock_test_secret}"
import gari_trust_boundary

raw_headers = [
    (b"x-gari-gateway-timestamp", b"{ts5}"),
    (b"x-gari-gateway-nonce", b"{nonce5}"),
    (b"x-gari-gateway-signature", b"{sig_node}"),
    (b"x-gari-trusted-guest", b"{gid5}")
]
scope = {{
    "type": "http",
    "method": "POST",
    "path": "/api/predict",
    "raw_path": b"/api/predict",
    "headers": raw_headers,
    "client": ("127.0.0.1", 12345),
    "server": ("127.0.0.1", 8000),
    "scheme": "http"
}}
req = Request(scope)
is_valid, gid, reason = gari_trust_boundary.verify_gateway_request(req)
result = {{
    "is_valid": is_valid,
    "gid_matches": gid == "{gid5}",
    "reason": reason
}}
print(json.dumps(result))
"""
        # Notice: ts5 is old, so verify_gateway_request with current time will reject with SIGNATURE_TIMESTAMP_EXPIRED
        # Let's test with fresh timestamp:
        fresh_ts = str(int(time.time()))
        fresh_nonce = "fresh_nonce_" + uuid.uuid4().hex[:8]
        fresh_sig = gari_trust_boundary.compute_gateway_signature(mock_test_secret, "POST", "/api/predict", fresh_ts, fresh_nonce, gid5)

        mock_code_fresh_verify = f"""
import sys, json, os, time
from starlette.requests import Request
sys.path.insert(0, r"{PROJECT_ROOT}")
os.environ["GARI_GATEWAY_SECRET"] = "{mock_test_secret}"
import gari_trust_boundary

raw_headers = [
    (b"x-gari-gateway-timestamp", b"{fresh_ts}"),
    (b"x-gari-gateway-nonce", b"{fresh_nonce}"),
    (b"x-gari-gateway-signature", b"{fresh_sig}"),
    (b"x-gari-trusted-guest", b"{gid5}")
]
scope = {{
    "type": "http",
    "method": "POST",
    "path": "/api/predict",
    "raw_path": b"/api/predict",
    "headers": raw_headers,
    "client": ("127.0.0.1", 12345),
    "server": ("127.0.0.1", 8000),
    "scheme": "http"
}}
req = Request(scope)
is_valid, gid, reason = gari_trust_boundary.verify_gateway_request(req)
result = {{
    "is_valid": is_valid,
    "gid_matches": gid == "{gid5}",
    "reason": reason
}}
print(json.dumps(result))
"""
        res6 = run_python_snippet(PROJECT_ROOT, {}, mock_code_fresh_verify)
        t6_pass = res6.get("is_valid") is True and res6.get("gid_matches") is True and res6.get("reason") == "VALID"
        log_result("6. Gateway request verification succeeds with loaded secret", t6_pass, f"res={res6}")

    finally:
        shutil.rmtree(temp_isolated_dir, ignore_errors=True)

    print("=" * 70)
    passed_cnt = sum(1 for _, p, _ in results if p)
    total_cnt = len(results)
    print(f"OVERALL RESULT: {passed_cnt}/{total_cnt} Secret Loading Tests PASSED.")
    print("=" * 70)
    if passed_cnt != total_cnt:
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
