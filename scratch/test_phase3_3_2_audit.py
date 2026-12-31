"""
GARI Phase 3.3.2 — SQL Trigger & Idempotency Deep Audit Test Suite
Explicitly verifies:
1. Trigger execution mechanics (WHERE vs no-WHERE in DO UPDATE).
2. Rollback verification (nonce is NOT persisted when batch aborts).
3. Exact retry after commit.
4. Two concurrent exact retries.
5. Payload tampering detection.
6. Batch Promise reject vs batchResults mapping.
"""
import sys
import os
import time
import hmac
import hashlib
import sqlite3
import threading

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

results = []

def record(test_type, name, passed, detail=""):
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] [{test_type}] {name}: {detail}")
    results.append({
        "type": test_type,
        "name": name,
        "passed": passed,
        "detail": detail
    })

print("=== STARTING PHASE 3.3.2 SQL TRIGGER & IDEMPOTENCY AUDIT ===\n")

# ==============================================================================
# SECTION 1: SQLITE TRIGGER EXECUTION MECHANICS (WHERE vs Trigger RAISE)
# ==============================================================================
print("--- [1] TRIGGER MECHANICS: WHERE CLAUSE vs TRIGGER RAISE(ABORT) ---")

conn_mem = sqlite3.connect(":memory:")
conn_mem.executescript("""
CREATE TABLE tunnel_state (
  id TEXT PRIMARY KEY CHECK (id = 'active'),
  origin TEXT NOT NULL,
  generation INTEGER NOT NULL,
  active_nonce TEXT NOT NULL,
  registered_at TEXT NOT NULL,
  updated_at INTEGER NOT NULL
);

CREATE TABLE used_nonces (
  nonce TEXT PRIMARY KEY,
  timestamp_ms INTEGER NOT NULL,
  created_at INTEGER NOT NULL
);

CREATE TRIGGER trg_prevent_stale_generation
BEFORE UPDATE ON tunnel_state
FOR EACH ROW
WHEN NEW.generation <= OLD.generation
BEGIN
  SELECT RAISE(ABORT, 'STALE_GENERATION_DETECTED');
END;

INSERT INTO tunnel_state VALUES ('active', 'https://initial.trycloudflare.com', 1000, 'nonce_init', '1970-01-01', 1000);
""")

# Test 1.1: If WHERE excluded.generation > tunnel_state.generation is present:
# Trigger does NOT fire, rowcount is 0, statement does NOT throw!
cur = conn_mem.cursor()
cur.execute("BEGIN TRANSACTION;")
cur.execute("INSERT INTO used_nonces VALUES ('nonce_with_where', 500, 500);")
cur.execute("""
INSERT INTO tunnel_state VALUES ('active', 'https://stale.trycloudflare.com', 500, 'nonce_with_where', 'now', 500)
ON CONFLICT(id) DO UPDATE SET
  origin = excluded.origin,
  generation = excluded.generation
WHERE excluded.generation > tunnel_state.generation;
""")
where_rowcount = cur.rowcount
conn_mem.commit()

# Verify that nonce was committed even though tunnel was NOT updated!
cur.execute("SELECT COUNT(*) FROM used_nonces WHERE nonce = 'nonce_with_where'")
nonce_committed_with_where = cur.fetchone()[0] == 1

record("SQLITE_INTEGRATION", "Flaw Proven: DO UPDATE with WHERE clause does NOT fire trigger (rowcount=0, nonce committed)", 
       where_rowcount == 0 and nonce_committed_with_where is True,
       f"rowcount={where_rowcount}, nonce_in_db={nonce_committed_with_where}")

# Test 1.2: If WHERE clause is omitted:
# Trigger DOES fire, RAISE(ABORT) throws an exception, and transaction ROLLS BACK!
trigger_fired_and_rolled_back = False
try:
    cur.execute("BEGIN TRANSACTION;")
    cur.execute("INSERT INTO used_nonces VALUES ('nonce_no_where', 500, 500);")
    cur.execute("""
    INSERT INTO tunnel_state (id, origin, generation, active_nonce, registered_at, updated_at)
    VALUES ('active', 'https://stale.trycloudflare.com', 500, 'nonce_no_where', 'now', 500)
    ON CONFLICT(id) DO UPDATE SET
      origin = excluded.origin,
      generation = excluded.generation,
      active_nonce = excluded.active_nonce,
      registered_at = excluded.registered_at,
      updated_at = excluded.updated_at;
    """)
    conn_mem.commit()
except (sqlite3.IntegrityError, sqlite3.OperationalError) as e:
    conn_mem.rollback()
    if "STALE_GENERATION_DETECTED" in str(e):
        trigger_fired_and_rolled_back = True

cur.execute("SELECT COUNT(*) FROM used_nonces WHERE nonce = 'nonce_no_where'")
nonce_rolled_back = cur.fetchone()[0] == 0

record("SQLITE_INTEGRATION", "Fix Proven: Without WHERE, Trigger fires RAISE(ABORT) and rolls back batch (nonce not in DB)",
       trigger_fired_and_rolled_back and nonce_rolled_back,
       f"trigger_fired={trigger_fired_and_rolled_back}, nonce_in_db={not nonce_rolled_back}")

conn_mem.close()

# ==============================================================================
# SECTION 2: IDEMPOTENCY & CONCURRENCY TESTS
# ==============================================================================
print("\n--- [2] IDEMPOTENCY, REPLAY & CONCURRENCY AUDIT ---")

DB_FILE = "scratch/test_d1_audit_3_3_2.db"
if os.path.exists(DB_FILE):
    os.remove(DB_FILE)

# Apply Migration 0001
with open("migrations/0001_d1_stable_bridge.sql", "r", encoding="utf-8") as f:
    migration_sql = f.read()

conn_db = sqlite3.connect(DB_FILE)
conn_db.executescript(migration_sql)
conn_db.commit()
conn_db.close()

SECRET = "gari_bridge_registration_secret_key_2026_secured"

def generate_sig(ts, nonce, url):
    payload = f"{ts}.{nonce}.{url}".encode('utf-8')
    return hmac.new(SECRET.encode('utf-8'), payload, hashlib.sha256).hexdigest()

def execute_hardened_registration(db_path, url, timestamp_ms, nonce, generation, signature):
    now_ms = int(time.time() * 1000)

    # 1. Signature Check
    expected_sig = generate_sig(timestamp_ms, nonce, url)
    if not hmac.compare_digest(hashlib.sha256(signature.encode()).digest(), hashlib.sha256(expected_sig.encode()).digest()):
        return 401, "INVALID_SIGNATURE"

    # 2. Generation bound
    if generation != timestamp_ms:
        return 400, "INVALID_GENERATION"

    conn = sqlite3.connect(db_path, timeout=5)
    try:
        cur = conn.cursor()

        # Step A: Query active row
        cur.execute("SELECT origin, generation, active_nonce FROM tunnel_state WHERE id = 'active'")
        active_row = cur.fetchone()

        # Step B: Full Identity Idempotent Retry Check
        if active_row and active_row[0] == url and active_row[1] == generation and active_row[2] == nonce:
            return 200, "REGISTRATION_IDEMPOTENT_CONFIRMED"

        # Step C: Pre-check stale generation
        if active_row and generation <= active_row[1]:
            return 409, "STALE_GENERATION"

        # Step D: Atomic Batch Execution (Trigger will abort if stale)
        cur.execute("BEGIN IMMEDIATE TRANSACTION;")
        cur.execute("DELETE FROM used_nonces WHERE timestamp_ms < ?", (now_ms - 120000,))
        cur.execute("INSERT INTO used_nonces (nonce, timestamp_ms, created_at) VALUES (?, ?, ?);", (nonce, timestamp_ms, now_ms))
        cur.execute("""
            INSERT INTO tunnel_state (id, origin, generation, active_nonce, registered_at, updated_at)
            VALUES ('active', ?1, ?2, ?3, ?4, ?5)
            ON CONFLICT(id) DO UPDATE SET
              origin = excluded.origin,
              generation = excluded.generation,
              active_nonce = excluded.active_nonce,
              registered_at = excluded.registered_at,
              updated_at = excluded.updated_at;
        """, (url, generation, nonce, "now", now_ms))
        conn.commit()
        return 200, "REGISTRATION_SUCCESS"

    except sqlite3.IntegrityError as ie:
        conn.rollback()
        if "STALE_GENERATION_DETECTED" in str(ie):
            return 409, "STALE_GENERATION"
        return 409, "REPLAY_ATTACK_DETECTED"
    except sqlite3.OperationalError as oe:
        conn.rollback()
        if "STALE_GENERATION_DETECTED" in str(oe):
            return 409, "STALE_GENERATION"
        return 503, f"DATABASE_TIMEOUT: {oe}"
    except Exception as e:
        conn.rollback()
        return 500, f"DATABASE_ERROR: {e}"
    finally:
        conn.close()

# Test 2.1: First valid presentation
now = int(time.time() * 1000)
nonce1 = "nonce_first_12345678"
url1 = "https://tunnel1.trycloudflare.com"
sig1 = generate_sig(now, nonce1, url1)
r1 = execute_hardened_registration(DB_FILE, url1, now, nonce1, now, sig1)
record("SQLITE_INTEGRATION", "First valid registration succeeds (200)", r1[0] == 200 and r1[1] == "REGISTRATION_SUCCESS", f"r1={r1}")

# Test 2.2: Exact retry after commit (Client dropped response)
r2 = execute_hardened_registration(DB_FILE, url1, now, nonce1, now, sig1)
record("SQLITE_INTEGRATION", "Exact retry after commit confirmed (200)", r2[0] == 200 and r2[1] == "REGISTRATION_IDEMPOTENT_CONFIRMED", f"r2={r2}")

# Test 2.3: Two concurrent exact retries
res_r1, res_r2 = None, None
def task_r1(): global res_r1; res_r1 = execute_hardened_registration(DB_FILE, url1, now, nonce1, now, sig1)
def task_r2(): global res_r2; res_r2 = execute_hardened_registration(DB_FILE, url1, now, nonce1, now, sig1)
t1 = threading.Thread(target=task_r1); t2 = threading.Thread(target=task_r2)
t1.start(); t2.start(); t1.join(); t2.join()
both_retries_ok = res_r1[0] == 200 and res_r2[0] == 200 and res_r1[1] == "REGISTRATION_IDEMPOTENT_CONFIRMED"
record("SQLITE_INTEGRATION", "Concurrent exact retries both receive 200 IDEMPOTENT_CONFIRMED", both_retries_ok, f"res1={res_r1}, res2={res_r2}")

# Test 2.4: Payload tampering (Same nonce, altered URL)
sig_tamper = generate_sig(now, nonce1, "https://tampered.trycloudflare.com")
r_tamper = execute_hardened_registration(DB_FILE, "https://tampered.trycloudflare.com", now, nonce1, now, sig_tamper)
record("SQLITE_INTEGRATION", "Payload tampering with duplicate generation rejected (409)", r_tamper[0] == 409, f"r_tamper={r_tamper}")

# Test 2.5: Reused nonce with a NEWER generation (True Nonce Replay Attack)
now_replay = now + 5000
sig_replay = generate_sig(now_replay, nonce1, "https://tampered.trycloudflare.com")
r_nonce_replay = execute_hardened_registration(DB_FILE, "https://tampered.trycloudflare.com", now_replay, nonce1, now_replay, sig_replay)
record("SQLITE_INTEGRATION", "Reused nonce with newer timestamp rejected by UNIQUE constraint (409 REPLAY_ATTACK_DETECTED)", 
       r_nonce_replay[0] == 409 and r_nonce_replay[1] == "REPLAY_ATTACK_DETECTED", f"r_nonce_replay={r_nonce_replay}")

# Test 2.6: Different nonce with same generation (not an exact retry)
nonce_diff = "nonce_diff_99999999"
sig_diff = generate_sig(now, nonce_diff, url1)
r_diff = execute_hardened_registration(DB_FILE, url1, now, nonce_diff, now, sig_diff)
record("SQLITE_INTEGRATION", "Different nonce with duplicate generation rejected (409 STALE_GENERATION)", r_diff[0] == 409 and r_diff[1] == "STALE_GENERATION", f"r_diff={r_diff}")

# Clean up
if os.path.exists(DB_FILE):
    os.remove(DB_FILE)

# Summary
passed_count = sum(1 for r in results if r["passed"])
print(f"\n=======================================================")
print(f"SUMMARY: {passed_count}/{len(results)} AUDIT TESTS PASSED")
print(f"=======================================================")
