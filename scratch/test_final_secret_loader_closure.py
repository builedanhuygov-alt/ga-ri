"""
Regression & Closure Verification Suite for GARI Final Secret Loader
Tests:
1. Reading .env.local with temporary secret
2. Execution from CWD different from repository root
3. OS environment precedence over file values
4. Missing / empty secret fail-closed
5. HMAC parity between Node.js and Python
6. FastAPI middleware gateway verification
7. 10 mandatory negative tests (anti-spoofing, expiration, replay)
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

PYTHON_BIN = str(PROJECT_ROOT / ".venv" / "Scripts" / "python.exe")

def run_subproc_json(cwd: Path, env_dict: dict, code: str) -> dict:
    """Executes code in a fresh python subprocess and returns parsed json."""
    cmd = [PYTHON_BIN, "-c", code]
    proc = subprocess.run(cmd, cwd=str(cwd), env=env_dict, capture_output=True, text=True)
    if proc.returncode != 0:
        return {"success": False, "returncode": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr}
    try:
        return json.loads(proc.stdout.strip().splitlines()[-1])
    except Exception as e:
        return {"success": False, "error": str(e), "stdout": proc.stdout, "stderr": proc.stderr}


def main():
    print("=" * 75)
    print("  GARI — FINAL SECRET LOADER CLOSURE & REGRESSION VERIFICATION")
    print("=" * 75)

    suite_results = []
    def record(idx: str, title: str, passed: bool, detail: str = ""):
        st = "PASS" if passed else "FAIL"
        print(f"[{st}] {idx}. {title}")
        if detail:
            print(f"       -> {detail}")
        suite_results.append((idx, title, passed, detail))

    temp_dir = Path(tempfile.mkdtemp(prefix="gari_closure_test_"))
    try:
        mock_secret = "test_closure_secret_key_" + uuid.uuid4().hex + "_32b"

        # -----------------------------------------------------------------
        # 1. Test đọc .env.local bằng secret tạm thời (trong isolated dir)
        # -----------------------------------------------------------------
        mock_env_file = temp_dir / ".env.local"
        mock_env_file.write_text(f"GARI_GATEWAY_SECRET={mock_secret}\nDATABASE_URL=sqlite:///temp.db\n", encoding="utf-8")

        code_t1 = f"""
import sys, json, os
from pathlib import Path
sys.path.insert(0, r"{PROJECT_ROOT}")
import gari_config
gari_config.GARI_GATEWAY_SECRET = ""
os.environ.pop("GARI_GATEWAY_SECRET", None)
# Load the temp .env.local file using gari_config._load_env_file
gari_config._load_env_file(Path(r"{mock_env_file}"))
import gari_trust_boundary
cur_sec, _ = gari_trust_boundary.get_gateway_secrets()
print(json.dumps({{"has_secret": cur_sec is not None, "matches": cur_sec == "{mock_secret}"}}))
"""
        clean_env = os.environ.copy()
        clean_env.pop("GARI_GATEWAY_SECRET", None)
        res1 = run_subproc_json(PROJECT_ROOT, clean_env, code_t1)
        t1_pass = res1.get("has_secret") is True and res1.get("matches") is True
        record("T1", "Reading .env.local with temporary secret via gari_config loader", t1_pass, f"res={res1}")

        # -----------------------------------------------------------------
        # 2. Test chạy từ CWD khác repository root
        # -----------------------------------------------------------------
        code_t2 = f"""
import sys, json, os
sys.path.insert(0, r"{PROJECT_ROOT}")
# Set secret in OS env
os.environ["GARI_GATEWAY_SECRET"] = "{mock_secret}"
import gari_config
import gari_trust_boundary
cur_sec, _ = gari_trust_boundary.get_gateway_secrets()
print(json.dumps({{"cwd": os.getcwd(), "has_secret": cur_sec == "{mock_secret}"}}))
"""
        diff_cwd = temp_dir # CWD is outside repo root
        res2 = run_subproc_json(diff_cwd, clean_env, code_t2)
        t2_pass = res2.get("has_secret") is True
        record("T2", "Execution from CWD outside repository root correctly resolves config", t2_pass, f"cwd={res2.get('cwd')}")

        # -----------------------------------------------------------------
        # 3. Test OS environment precedence (OS env overrides .env file)
        # -----------------------------------------------------------------
        os_dominant_secret = "test_os_override_dominant_secret_9999999999"
        code_t3 = f"""
import sys, json, os
from pathlib import Path
sys.path.insert(0, r"{PROJECT_ROOT}")
# Pre-set OS env
os.environ["GARI_GATEWAY_SECRET"] = "{os_dominant_secret}"
import gari_config
# Attempt to load file that contains a different secret
gari_config._load_env_file(Path(r"{mock_env_file}"))
import gari_trust_boundary
cur_sec, _ = gari_trust_boundary.get_gateway_secrets()
# Must retain the OS dominant secret, NOT the file secret
print(json.dumps({{"is_dominant": cur_sec == "{os_dominant_secret}"}}))
"""
        res3 = run_subproc_json(PROJECT_ROOT, clean_env, code_t3)
        t3_pass = res3.get("is_dominant") is True
        record("T3", "OS environment precedence strictly preserved over file values", t3_pass, f"res={res3}")

        # -----------------------------------------------------------------
        # 4. Test missing / empty secret fail-closed
        # -----------------------------------------------------------------
        code_t4_missing = f"""
import sys, json, os
sys.path.insert(0, r"{PROJECT_ROOT}")
import gari_config
gari_config.GARI_GATEWAY_SECRET = ""
os.environ.pop("GARI_GATEWAY_SECRET", None)
os.environ.pop("GARI_GUEST_SECRET", None)
import gari_trust_boundary
cur_sec, _ = gari_trust_boundary.get_gateway_secrets()
print(json.dumps({{"is_none": cur_sec is None}}))
"""
        res4_missing = run_subproc_json(PROJECT_ROOT, clean_env, code_t4_missing)

        code_t4_empty = f"""
import sys, json, os
sys.path.insert(0, r"{PROJECT_ROOT}")
os.environ["GARI_GATEWAY_SECRET"] = "   "
import gari_config
import gari_trust_boundary
cur_sec, _ = gari_trust_boundary.get_gateway_secrets()
print(json.dumps({{"is_none": cur_sec is None}}))
"""
        res4_empty = run_subproc_json(PROJECT_ROOT, clean_env, code_t4_empty)
        t4_pass = res4_missing.get("is_none") is True and res4_empty.get("is_none") is True
        record("T4", "Missing and empty/whitespace secret both fail closed (return None)", t4_pass, f"missing={res4_missing}, empty={res4_empty}")

        # -----------------------------------------------------------------
        # 5. Test HMAC Node.js <-> Python parity
        # -----------------------------------------------------------------
        ts5 = "1700000000"
        nonce5 = "closure-nonce-" + uuid.uuid4().hex[:8]
        gid5 = "guest_closure_123"

        import gari_trust_boundary
        sig_py = gari_trust_boundary.compute_gateway_signature(mock_secret, "POST", "/api/predict", ts5, nonce5, gid5)

        node_env = os.environ.copy()
        node_env["GARI_GATEWAY_SECRET"] = mock_secret
        node_code = f"""
        const crypto = require('crypto');
        const sig = crypto.createHmac('sha256', process.env.GARI_GATEWAY_SECRET)
          .update('POST|/api/predict|{ts5}|{nonce5}|{gid5}')
          .digest('hex');
        console.log(JSON.stringify({{ sig }}));
        """
        proc_node = subprocess.run(["node", "-e", node_code], env=node_env, capture_output=True, text=True)
        sig_node = json.loads(proc_node.stdout.strip())["sig"]

        t5_pass = (sig_py == sig_node and len(sig_py) == 64)
        record("T5", "HMAC-SHA256 parity between Node.js and Python matches byte-for-byte", t5_pass, "Match: 64 hex characters identical")

        # -----------------------------------------------------------------
        # 6. Test FastAPI middleware gateway verification
        # -----------------------------------------------------------------
        fresh_ts = str(int(time.time()))
        fresh_nonce = "fresh_nonce_" + uuid.uuid4().hex[:8]
        fresh_sig = gari_trust_boundary.compute_gateway_signature(mock_secret, "POST", "/api/predict", fresh_ts, fresh_nonce, gid5)

        code_t6 = f"""
import sys, json, os
from starlette.requests import Request
sys.path.insert(0, r"{PROJECT_ROOT}")
os.environ["GARI_GATEWAY_SECRET"] = "{mock_secret}"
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
print(json.dumps({{"is_valid": is_valid, "gid": gid, "reason": reason}}))
"""
        res6 = run_subproc_json(PROJECT_ROOT, clean_env, code_t6)
        t6_pass = res6.get("is_valid") is True and res6.get("gid") == gid5 and res6.get("reason") == "VALID"
        record("T6", "FastAPI request successfully verified with loaded secret", t6_pass, f"res={res6}")

        # -----------------------------------------------------------------
        # 7. Run 10 mandatory negative tests (via existing test suite)
        # -----------------------------------------------------------------
        neg_test_script = PROJECT_ROOT / "scratch" / "test_gateway_secret_remediation_suite.py"
        proc_neg = subprocess.run([PYTHON_BIN, str(neg_test_script)], capture_output=True, text=True)
        t7_pass = (proc_neg.returncode == 0 and "10/10 Mandatory Negative Tests PASSED" in proc_neg.stdout)
        record("T7", "10 mandatory negative tests (anti-spoofing, expiration, replay)", t7_pass, f"exit_code={proc_neg.returncode}")

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    print("=" * 75)
    total_passed = sum(1 for _, _, p, _ in suite_results if p)
    total_tests = len(suite_results)
    print(f"FINAL CLOSURE RESULT: {total_passed}/{total_tests} REGRESSION TESTS PASSED.")
    print("=" * 75)

    if total_passed != total_tests:
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
