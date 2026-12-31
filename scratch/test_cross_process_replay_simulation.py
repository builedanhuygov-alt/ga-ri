"""
scratch/test_cross_process_replay_simulation.py
Simulates Cross-Process Replay Protection, Concurrency Races, and Process Restarts.
"""

import multiprocessing
import os
import sys
import time
import uuid

# Ensure root directory is on PYTHONPATH
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import gari_trust_boundary


def worker_attempt_nonce(nonce: str, ts: float, now: float, result_queue: multiprocessing.Queue):
    """Function executed in a completely separate OS process with its own memory space."""
    res = gari_trust_boundary.record_nonce_atomic(nonce, ts, now)
    result_queue.put(res)


def test_01_two_processes_same_nonce():
    """1. Hai backend process cùng nhận một nonce -> Chỉ 1 process thành công."""
    gari_trust_boundary.clear_nonce_cache_for_testing()
    nonce = f"test-cross-proc-{uuid.uuid4().hex}"
    now = time.time()
    ts = now

    q1 = multiprocessing.Queue()
    q2 = multiprocessing.Queue()

    p1 = multiprocessing.Process(target=worker_attempt_nonce, args=(nonce, ts, now, q1))
    p2 = multiprocessing.Process(target=worker_attempt_nonce, args=(nonce, ts, now, q2))

    p1.start()
    p1.join()
    p2.start()
    p2.join()

    res1 = q1.get()
    res2 = q2.get()

    assert res1 is True, f"Process 1 expected True, got {res1}"
    assert res2 is False, f"Process 2 expected False (Replay detected across processes), got {res2}"


def test_02_process_a_first_then_process_b_later():
    """2. Process A nhận nonce trước, process B nhận lại sau -> Process B bị từ chối."""
    gari_trust_boundary.clear_nonce_cache_for_testing()
    nonce = f"test-proc-a-b-{uuid.uuid4().hex}"
    now = time.time()

    q_a = multiprocessing.Queue()
    p_a = multiprocessing.Process(target=worker_attempt_nonce, args=(nonce, now, now, q_a))
    p_a.start()
    p_a.join()
    res_a = q_a.get()
    assert res_a is True, "Process A must accept new nonce"

    # Some time later, Process B runs
    time.sleep(0.1)
    q_b = multiprocessing.Queue()
    p_b = multiprocessing.Process(target=worker_attempt_nonce, args=(nonce, now, time.time(), q_b))
    p_b.start()
    p_b.join()
    res_b = q_b.get()
    assert res_b is False, f"Process B must reject replayed nonce from Process A, got {res_b}"


def test_03_restart_process_then_resubmit_old_nonce():
    """3. Restart process rồi gửi lại nonce cũ -> Vẫn bị từ chối do SQLite lưu persistent."""
    gari_trust_boundary.clear_nonce_cache_for_testing()
    nonce = f"test-restart-{uuid.uuid4().hex}"
    now = time.time()

    # Step 1: Process records nonce
    res1 = gari_trust_boundary.record_nonce_atomic(nonce, now, now)
    assert res1 is True, "First recording must succeed"

    # Step 2: Simulate process crash/restart: Wipe ALL memory caches
    gari_trust_boundary._SEEN_NONCES.clear()
    assert len(gari_trust_boundary._SEEN_NONCES) == 0, "Memory cache must be empty after restart"

    # Step 3: Resubmit identical nonce within 300s window
    res2 = gari_trust_boundary.record_nonce_atomic(nonce, now, now + 1.0)
    assert res2 is False, f"Must reject replay even after memory restart, got {res2}"


def test_04_concurrent_requests_race():
    """4. Hai request đồng thời sử dụng cùng nonce -> Race condition handled cleanly, exactly 1 wins."""
    gari_trust_boundary.clear_nonce_cache_for_testing()
    nonce = f"test-race-{uuid.uuid4().hex}"
    now = time.time()

    q = multiprocessing.Queue()
    p1 = multiprocessing.Process(target=worker_attempt_nonce, args=(nonce, now, now, q))
    p2 = multiprocessing.Process(target=worker_attempt_nonce, args=(nonce, now, now, q))

    p1.start()
    p2.start()
    p1.join()
    p2.join()

    results = [q.get(), q.get()]
    assert results.count(True) == 1, f"Expected exactly 1 True, got {results}"
    assert results.count(False) == 1, f"Expected exactly 1 False, got {results}"


def test_05_ttl_cleanup_and_expired_nonces():
    """5. Nonce hết TTL được xử lý đúng -> Pruned from DB and expired timestamps rejected."""
    gari_trust_boundary.clear_nonce_cache_for_testing()
    old_nonce = f"test-expired-{uuid.uuid4().hex}"
    now = time.time()
    old_ts = now - 400.0  # 400s ago (> 300s TTL)

    # Insert an old record directly into SQLite to test DB cleanup
    with gari_trust_boundary._DB_LOCK:
        with gari_trust_boundary._get_nonce_db() as conn:
            conn.execute(
                "INSERT INTO gateway_nonces (nonce, timestamp, created_at) VALUES (?, ?, ?)",
                (old_nonce, old_ts, old_ts)
            )
            conn.commit()

    # Trigger cleanup by recording a new nonce with current time
    new_nonce = f"test-fresh-{uuid.uuid4().hex}"
    gari_trust_boundary._LAST_CLEANUP_TS = 0.0  # Force cleanup trigger
    res_fresh = gari_trust_boundary.record_nonce_atomic(new_nonce, now, now)
    assert res_fresh is True

    # Verify old nonce was pruned from DB
    with gari_trust_boundary._DB_LOCK:
        with gari_trust_boundary._get_nonce_db() as conn:
            cur = conn.cursor()
            cur.execute("SELECT count(*) FROM gateway_nonces WHERE nonce = ?", (old_nonce,))
            cnt = cur.fetchone()[0]
            assert cnt == 0, f"Expected expired nonce to be pruned from DB, but found {cnt}"


if __name__ == "__main__":
    multiprocessing.freeze_support()
    tests = [
        ("Test 1: Two processes same nonce (Cross-process replay rejection)", test_01_two_processes_same_nonce),
        ("Test 2: Process A first, then Process B later", test_02_process_a_first_then_process_b_later),
        ("Test 3: Process restart simulation with persistent SQLite retention", test_03_restart_process_then_resubmit_old_nonce),
        ("Test 4: Concurrent race between two processes", test_04_concurrent_requests_race),
        ("Test 5: TTL cleanup and expired nonce pruning", test_05_ttl_cleanup_and_expired_nonces),
    ]

    print("=" * 70)
    print(">> GARI CROSS-PROCESS & PERSISTENT REPLAY PROTECTION SUITE")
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
    print(f"RESULTS: {passed}/{len(tests)} PASSED, {failed} FAILED")
    print("=" * 70)
    sys.exit(0 if failed == 0 else 1)
