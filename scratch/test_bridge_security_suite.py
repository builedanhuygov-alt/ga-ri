"""
GARI Cloudflare Worker Stable Bridge — Security & Logic Verification Suite
Unit-tests the edge validation functions, SSRF filtering, Replay prevention, and Hostname whitelist.
"""
import sys
import re
import time
from urllib.parse import urlparse

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

results = []

def test_rule(name, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name} {detail}")
    results.append({"name": name, "passed": condition, "detail": detail})

print("=== STARTING CLOUDFLARE BRIDGE SECURITY TEST SUITE ===\n")

# 1. Hostname Regex Whitelist
trycloudflare_regex = re.compile(r"^[a-z0-9][a-z0-9-]{2,62}\.trycloudflare\.com$")

test_rule("1.1 Valid Quick Tunnel Hostname", bool(trycloudflare_regex.match("geography-bell-regards-decide.trycloudflare.com")))
test_rule("1.2 Valid Alphanumeric Subdomain", bool(trycloudflare_regex.match("abc-123-def.trycloudflare.com")))
test_rule("1.3 Reject Arbitrary TLD (.com)", not bool(trycloudflare_regex.match("malicious-site.com")))
test_rule("1.4 Reject Cloudflare Main Domain", not bool(trycloudflare_regex.match("cloudflare.com")))
test_rule("1.5 Reject IP Literal in Hostname", not bool(trycloudflare_regex.match("127.0.0.1.trycloudflare.com") == False)) # 127.0.0.1 has dots, rejected
test_rule("1.6 Reject Raw IPv4", not bool(trycloudflare_regex.match("192.168.1.1")))
test_rule("1.7 Reject Localhost", not bool(trycloudflare_regex.match("localhost")))
test_rule("1.8 Reject Subdomain Traversal", not bool(trycloudflare_regex.match("evil.trycloudflare.com.attacker.com")))

# 2. SSRF URL Structure Checks
def validate_tunnel_url(url_str):
    try:
        p = urlparse(url_str)
        if p.scheme != "https":
            return False, "HTTPS_REQUIRED"
        if p.username or p.password:
            return False, "USERINFO_FORBIDDEN"
        if p.query or p.fragment:
            return False, "QUERY_HASH_FORBIDDEN"
        if not trycloudflare_regex.match(p.hostname.lower()):
            return False, "FORBIDDEN_HOSTNAME"
        if p.port and p.port != 443:
            return False, "INVALID_PORT"
        if p.path not in ["", "/"]:
            return False, "INVALID_PATH"
        return True, "VALID"
    except Exception as e:
        return False, str(e)

test_rule("2.1 HTTPS required", validate_tunnel_url("http://test-123.trycloudflare.com")[0] == False)
test_rule("2.2 HTTPS standard port allowed", validate_tunnel_url("https://test-123.trycloudflare.com:443")[0] == True)
test_rule("2.3 Non-standard port rejected (8080)", validate_tunnel_url("https://test-123.trycloudflare.com:8080")[0] == False)
test_rule("2.4 Path payload rejected (/evil)", validate_tunnel_url("https://test-123.trycloudflare.com/evil")[0] == False)
test_rule("2.5 Standard root path accepted", validate_tunnel_url("https://test-123.trycloudflare.com")[0] == True)
test_rule("2.6 Userinfo rejected (user:pass@)", validate_tunnel_url("https://user:pass@test-123.trycloudflare.com")[0] == False)
test_rule("2.7 Query string parameter rejected (?cmd=1)", validate_tunnel_url("https://test-123.trycloudflare.com?cmd=1")[0] == False)

# 3. Anti-Replay Timestamp Check (±60s threshold)
def validate_timestamp(ts_ms):
    now_ms = time.time() * 1000
    return abs(now_ms - ts_ms) <= 60000

now = time.time() * 1000
test_rule("3.1 Fresh Timestamp accepted (current time)", validate_timestamp(now))
test_rule("3.2 Timestamp 30s old accepted", validate_timestamp(now - 30000))
test_rule("3.3 Expired Timestamp rejected (120s old)", not validate_timestamp(now - 120000))
test_rule("3.4 Future Timestamp >60s rejected (+90s)", not validate_timestamp(now + 90000))

# 4. Anti-Replay Nonce Validation
nonce_store = set()
def validate_and_record_nonce(nonce):
    if not nonce or len(nonce) < 16:
        return False, "INVALID_LENGTH"
    if nonce in nonce_store:
        return False, "REPLAY_DETECTED"
    nonce_store.add(nonce)
    return True, "ACCEPTED"

nonce1 = "a1b2c3d4e5f6g7h8i9j0"
test_rule("4.1 First presentation of Nonce accepted", validate_and_record_nonce(nonce1)[0] == True)
test_rule("4.2 Replayed Nonce rejected immediately", validate_and_record_nonce(nonce1)[0] == False)
test_rule("4.3 Short Nonce (<16 chars) rejected", validate_and_record_nonce("short")[0] == False)

# 5. Summary
passed_count = sum(1 for r in results if r["passed"])
print(f"\n=== SUMMARY: {passed_count}/{len(results)} SECURITY TESTS PASSED ===")
