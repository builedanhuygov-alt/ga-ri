"""
GARI Phase 3.3 — D1 Atomic Registration & Replay-Protection Verification Suite
Tests SQLite / D1 transactional semantics across all 10 security test cases (A-J),
plus timing-safe comparison robustness under varied inputs.
"""
import sys
import os
import re
import time
import json
import hmac
import hashlib
import sqlite3
import threading
import urllib.request
import urllib.error

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

test_results = []

def record(category, name, passed, detail=""):
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] [{category}] {name}: {detail}")
    test_results.append({
        "category": category,
        "name": name,
        "passed": passed,
        "detail": detail
    })

print("=== STARTING PHASE 3.3 D1 ATOMIC VERIFICATION SUITE ===\n")

# ==============================================================================
# SECTION 1: TIMING-SAFE COMPARISON STRESS TESTS
# ==============================================================================
print("--- [1] TIMING-SAFE COMPARISON EDGE CASES ---")

def timing_safe_equal_sha256(a, b) -> bool:
    if not isinstance(a, str) or not isinstance(b, str):
        return False
    # Length bounds: Protect against ReDoS / CPU exhaustion
    if len(a) > 512 or len(b) > 512:
        return False
    if len(a) == 0 or len(b) == 0:
        return False
    try:
        a_hash = hashlib.sha256(a.encode('utf-8')).digest()
        b_hash = hashlib.sha256(b.encode('utf-8')).digest()
        return hmac.compare_digest(a_hash, b_hash)
    except Exception:
        return False

record("TIMING_SAFE", "Identical standard tokens", timing_safe_equal_sha256("gari_secret_token_123", "gari_secret_token_123") is True)
record("TIMING_SAFE", "Different length tokens", timing_safe_equal_sha256("short", "much_longer_token_value_abc") is False)
record("TIMING_SAFE", "Empty string input a", timing_safe_equal_sha256("", "valid_secret") is False)
record("TIMING_SAFE", "Empty string input b", timing_safe_equal_sha256("valid_secret", "") is False)
record("TIMING_SAFE", "Both inputs empty", timing_safe_equal_sha256("", "") is False)
record("TIMING_SAFE", "Non-string input (None, int)", timing_safe_equal_sha256(None, "valid_secret") is False and timing_safe_equal_sha256("valid_secret", 12345) is False)
record("TIMING_SAFE", "Oversized input >512 chars (bounded reject)", timing_safe_equal_sha256("A" * 513, "A" * 513) is False)
record("TIMING_SAFE", "Max allowed length (512 chars) matched", timing_safe_equal_sha256("A" * 512, "A" * 512) is True)
record("TIMING_SAFE", "Unicode / UTF-8 multi-byte characters", timing_safe_equal_sha256("khóa_bí_mật_gari_2026", "khóa_bí_mật_gari_2026") is True)
record("TIMING_SAFE", "Unicode character variation mismatch", timing_safe_equal_sha256("khóa_bí_mật_gari_2026", "khoa_bi_mat_gari_2026") is False)

# ==============================================================================
# SECTION 2: D1 / SQLITE ATOMIC REGISTRATION TESTS (CASES A - J)
# ==============================================================================
print("\n--- [2] D1 ATOMIC TRANSACTIONS & REPLAY DEFENSE (CASES A - J) ---")

DB_FILE = "scratch/test_d1_sim.db"
if os.path.exists(DB_FILE):
    os.remove(DB_FILE)

# Setup schema matching D1 migration
conn_init = sqlite3.connect(DB_FILE)
cur_init = conn_init.cursor()
cur_init.execute("""
CREATE TABLE IF NOT EXISTS tunnel_state (
  id TEXT PRIMARY KEY CHECK (id = 'active'),
  origin TEXT NOT NULL,
  generation INTEGER NOT NULL,
  registered_at TEXT NOT NULL,
  updated_at INTEGER NOT NULL
);
""")
cur_init.execute("""
CREATE TABLE IF NOT EXISTS used_nonces (
  nonce TEXT PRIMARY KEY,
  timestamp_ms INTEGER NOT NULL,
  created_at INTEGER NOT NULL
);
""")
cur_init.execute("CREATE INDEX IF NOT EXISTS idx_nonces_timestamp ON used_nonces(timestamp_ms);")
# Seed initial state with generation 1000
cur_init.execute("INSERT OR REPLACE INTO tunnel_state VALUES ('active', 'https://baseline.trycloudflare.com', 1000, '2026-11-17T00:00:00Z', 1000);")
conn_init.commit()
conn_init.close()

SECRET = "gari_bridge_registration_secret_key_2026_secured"

def generate_sig(ts, nonce, url):
    payload = f"{ts}.{nonce}.{url}".encode('utf-8')
    return hmac.new(SECRET.encode('utf-8'), payload, hashlib.sha256).hexdigest()

def execute_d1_registration(db_path, url, timestamp_ms, nonce, generation, signature, fail_simulate=None):
    now_ms = int(time.time() * 1000)

    # 1. Timestamp validation (±60s)
    if abs(now_ms - timestamp_ms) > 60000:
        return 400, "REGISTRATION_TIMESTAMP_EXPIRED"

    # 2. Signature verification
    expected_sig = generate_sig(timestamp_ms, nonce, url)
    if not timing_safe_equal_sha256(signature, expected_sig):
        return 401, "INVALID_SIGNATURE"

    # 3. Generation binding
    if generation != timestamp_ms:
        return 400, "INVALID_GENERATION"

    # 4. Atomic Database Operation (Simulating D1 env.DB.batch)
    conn = sqlite3.connect(db_path, timeout=5)
    try:
        cur = conn.cursor()

        # Check idempotent retry (Case J):
        cur.execute("SELECT origin, generation FROM tunnel_state WHERE id = 'active'")
        row = cur.fetchone()
        if row and row[0] == url and row[1] == generation:
            # Check if this exact nonce was already used for this exact active state
            cur.execute("SELECT nonce FROM used_nonces WHERE nonce = ?", (nonce,))
            if cur.fetchone():
                return 200, "REGISTRATION_IDEMPOTENT_CONFIRMED"

        if fail_simulate == "DB_TIMEOUT":
            raise sqlite3.OperationalError("database is locked (timeout)")
        if fail_simulate == "DB_ERROR":
            raise sqlite3.DatabaseError("disk I/O error")

        # Atomic Transaction (Simulating D1 env.DB.batch)
        cur.execute("BEGIN IMMEDIATE TRANSACTION;")
        # Prune old nonces (>120s old)
        cur.execute("DELETE FROM used_nonces WHERE timestamp_ms < ?", (now_ms - 120000,))
        
        # 1. Nonce uniqueness check (PRIMARY KEY constraint)
        # In D1 batch, this statement executes first. If nonce exists, throws UNIQUE constraint error.
        cur.execute("INSERT INTO used_nonces (nonce, timestamp_ms, created_at) VALUES (?, ?, ?);", (nonce, timestamp_ms, now_ms))

        # 2. Check stale generation
        if row and generation <= row[1]:
            conn.rollback()
            return 409, "STALE_GENERATION"
        # Upsert active state
        cur.execute("""
            INSERT INTO tunnel_state (id, origin, generation, registered_at, updated_at)
            VALUES ('active', ?1, ?2, ?3, ?4)
            ON CONFLICT(id) DO UPDATE SET
              origin = excluded.origin,
              generation = excluded.generation,
              registered_at = excluded.registered_at,
              updated_at = excluded.updated_at
            WHERE excluded.generation > tunnel_state.generation;
        """, (url, generation, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), now_ms))
        conn.commit()
        return 200, "REGISTRATION_SUCCESS"
    except sqlite3.IntegrityError:
        conn.rollback()
        return 409, "REPLAY_ATTACK_DETECTED"
    except sqlite3.OperationalError as oe:
        conn.rollback()
        return 503, f"DATABASE_TIMEOUT: {oe}"
    except Exception as e:
        conn.rollback()
        return 500, f"DATABASE_ERROR: {e}"
    finally:
        conn.close()

# TEST A: Concurrent Requests with Same Nonce and Same Signature
now = int(time.time() * 1000)
nonce_a = "nonce_case_a_concurrent_12345"
url_a = "https://tunnel-a.trycloudflare.com"
sig_a = generate_sig(now, nonce_a, url_a)

res_a1, res_a2 = None, None
def task_a1(): global res_a1; res_a1 = execute_d1_registration(DB_FILE, url_a, now, nonce_a, now, sig_a)
def task_a2(): global res_a2; res_a2 = execute_d1_registration(DB_FILE, url_a, now, nonce_a, now, sig_a)
ta1 = threading.Thread(target=task_a1); ta2 = threading.Thread(target=task_a2)
ta1.start(); ta2.start(); ta1.join(); ta2.join()

case_a_passed = (res_a1[0] == 200 and res_a2[0] == 409) or (res_a1[0] == 409 and res_a2[0] == 200)
record("D1_INTEGRATION", "Case A: Concurrent same nonce -> Exactly 1 accepts, 1 rejects 409", case_a_passed, f"A1={res_a1}, A2={res_a2}")

# TEST B: Same Nonce from Two Different Clients
now_b = int(time.time() * 1000)
nonce_b = "nonce_case_b_shared_12345"
url_b1 = "https://client1.trycloudflare.com"
url_b2 = "https://client2.trycloudflare.com"
sig_b1 = generate_sig(now_b, nonce_b, url_b1)
sig_b2 = generate_sig(now_b, nonce_b, url_b2)

r_b1 = execute_d1_registration(DB_FILE, url_b1, now_b, nonce_b, now_b, sig_b1)
r_b2 = execute_d1_registration(DB_FILE, url_b2, now_b, nonce_b, now_b, sig_b2)
case_b_passed = (r_b1[0] == 200 and r_b2[0] == 409 and r_b2[1] == "REPLAY_ATTACK_DETECTED")
record("D1_INTEGRATION", "Case B: Same nonce across different clients -> 2nd rejected with 409", case_b_passed, f"Client1={r_b1}, Client2={r_b2}")

# TEST C: Two Valid Generations Arriving Out-of-Order
now_c = int(time.time() * 1000)
gen_newer = now_c + 500
gen_older = now_c + 100
nonce_c_newer = "nonce_case_c_newer_12345"
nonce_c_older = "nonce_case_c_older_12345"
url_c = "https://tunnel-c.trycloudflare.com"

# Newer arrives first
r_c_newer = execute_d1_registration(DB_FILE, url_c, gen_newer, nonce_c_newer, gen_newer, generate_sig(gen_newer, nonce_c_newer, url_c))
# Older arrives second
r_c_older = execute_d1_registration(DB_FILE, url_c, gen_older, nonce_c_older, gen_older, generate_sig(gen_older, nonce_c_older, url_c))
case_c_passed = (r_c_newer[0] == 200 and r_c_older[0] == 409 and r_c_older[1] == "STALE_GENERATION")
record("D1_INTEGRATION", "Case C: Out-of-order generations -> Stale older gen rejected with 409", case_c_passed, f"Newer={r_c_newer}, Older={r_c_older}")

# TEST D: Valid Request Replayed After Acceptance
now_d = int(time.time() * 1000) + 1000
nonce_d = "nonce_case_d_replay_12345"
url_d = "https://tunnel-d.trycloudflare.com"
sig_d = generate_sig(now_d, nonce_d, url_d)

r_d_first = execute_d1_registration(DB_FILE, url_d, now_d, nonce_d, now_d, sig_d)
r_d_replay = execute_d1_registration(DB_FILE, "https://tampered.trycloudflare.com", now_d, nonce_d, now_d, generate_sig(now_d, nonce_d, "https://tampered.trycloudflare.com"))
case_d_passed = (r_d_first[0] == 200 and r_d_replay[0] == 409 and r_d_replay[1] == "REPLAY_ATTACK_DETECTED")
record("D1_INTEGRATION", "Case D: Replay of used nonce with altered target -> Rejected with 409", case_d_passed, f"First={r_d_first}, Replay={r_d_replay}")

# TEST E: Expired Request
now_e = int(time.time() * 1000) - 65000 # 65s in past
nonce_e = "nonce_case_e_expired_12345"
url_e = "https://tunnel-e.trycloudflare.com"
r_e = execute_d1_registration(DB_FILE, url_e, now_e, nonce_e, now_e, generate_sig(now_e, nonce_e, url_e))
record("D1_INTEGRATION", "Case E: Expired timestamp (-65s) -> Rejected with 400", r_e[0] == 400 and r_e[1] == "REGISTRATION_TIMESTAMP_EXPIRED", f"Result={r_e}")

# TEST F: Wrong HMAC Signature
now_f = int(time.time() * 1000) + 2000
nonce_f = "nonce_case_f_bad_sig_12345"
url_f = "https://tunnel-f.trycloudflare.com"
r_f = execute_d1_registration(DB_FILE, url_f, now_f, nonce_f, now_f, "0" * 64)
record("D1_INTEGRATION", "Case F: Wrong HMAC signature -> Rejected with 401", r_f[0] == 401 and r_f[1] == "INVALID_SIGNATURE", f"Result={r_f}")

# TEST G: Two Different Valid Registrations at the Same Time
now_g1 = int(time.time() * 1000) + 3000
now_g2 = now_g1 + 10 # 10ms later
nonce_g1 = "nonce_case_g1_diff_12345"
nonce_g2 = "nonce_case_g2_diff_12345"
url_g1 = "https://tunnel-g1.trycloudflare.com"
url_g2 = "https://tunnel-g2.trycloudflare.com"

res_g1, res_g2 = None, None
def task_g1(): global res_g1; res_g1 = execute_d1_registration(DB_FILE, url_g1, now_g1, nonce_g1, now_g1, generate_sig(now_g1, nonce_g1, url_g1))
def task_g2(): global res_g2; res_g2 = execute_d1_registration(DB_FILE, url_g2, now_g2, nonce_g2, now_g2, generate_sig(now_g2, nonce_g2, url_g2))
tg1 = threading.Thread(target=task_g1); tg2 = threading.Thread(target=task_g2)
tg1.start(); tg2.start(); tg1.join(); tg2.join()

# At least one succeeded, and the final DB state must match the higher generation
conn_chk = sqlite3.connect(DB_FILE)
cur_chk = conn_chk.cursor()
cur_chk.execute("SELECT origin, generation FROM tunnel_state WHERE id = 'active'")
final_state = cur_chk.fetchone()
conn_chk.close()
case_g_passed = final_state[1] == now_g2 and final_state[0] == url_g2
record("D1_INTEGRATION", "Case G: Concurrent distinct registrations -> Higher generation prevails", case_g_passed, f"Final State={final_state}")

# TEST H: D1 Timeout Handling
now_h = int(time.time() * 1000) + 4000
nonce_h = "nonce_case_h_timeout_12345"
url_h = "https://tunnel-h.trycloudflare.com"
r_h = execute_d1_registration(DB_FILE, url_h, now_h, nonce_h, now_h, generate_sig(now_h, nonce_h, url_h), fail_simulate="DB_TIMEOUT")
record("D1_INTEGRATION", "Case H: D1 Timeout -> Handled cleanly with 503 DATABASE_TIMEOUT", r_h[0] == 503 and "DATABASE_TIMEOUT" in r_h[1], f"Result={r_h}")

# TEST I: Database Error / Unavailable
now_i = int(time.time() * 1000) + 5000
nonce_i = "nonce_case_i_dberr_12345"
url_i = "https://tunnel-i.trycloudflare.com"
r_i = execute_d1_registration(DB_FILE, url_i, now_i, nonce_i, now_i, generate_sig(now_i, nonce_i, url_i), fail_simulate="DB_ERROR")
record("D1_INTEGRATION", "Case I: Database I/O error -> Handled cleanly with 500 DATABASE_ERROR", r_i[0] == 500 and "DATABASE_ERROR" in r_i[1], f"Result={r_i}")

# TEST J: Network Error Retry Where Previous Request Succeeded (Idempotent Retry)
now_j = int(time.time() * 1000) + 6000
nonce_j = "nonce_case_j_idempotent_12345"
url_j = "https://tunnel-j.trycloudflare.com"
sig_j = generate_sig(now_j, nonce_j, url_j)

# Initial successful registration
r_j_initial = execute_d1_registration(DB_FILE, url_j, now_j, nonce_j, now_j, sig_j)
# Client re-sends exact same request (simulating packet drop on response)
r_j_retry = execute_d1_registration(DB_FILE, url_j, now_j, nonce_j, now_j, sig_j)
case_j_passed = (r_j_initial[0] == 200 and r_j_retry[0] == 200 and r_j_retry[1] == "REGISTRATION_IDEMPOTENT_CONFIRMED")
record("D1_INTEGRATION", "Case J: Idempotent retry of active registration -> Confirmed 200", case_j_passed, f"Initial={r_j_initial}, Retry={r_j_retry}")

# Clean up temporary test db
if os.path.exists(DB_FILE):
    os.remove(DB_FILE)

# Summary
passed_count = sum(1 for r in test_results if r["passed"])
print(f"\n=======================================================")
print(f"SUMMARY: {passed_count}/{len(test_results)} PHASE 3.3 VERIFICATION TESTS PASSED")
print(f"=======================================================")
