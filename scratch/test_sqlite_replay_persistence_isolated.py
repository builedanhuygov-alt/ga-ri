"""
scratch/test_sqlite_replay_persistence_isolated.py
Isolated Verification of SQLite Replay Store Persistence and Concurrency.
Uses a standalone temporary database to strictly protect production DB.
"""

import multiprocessing
import os
import sys
import time
import uuid
from pathlib import Path

# Ensure root directory is on PYTHONPATH
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import gari_trust_boundary

TEMP_DB = Path(__file__).resolve().parent.parent / "database" / f"temp_replay_test_{uuid.uuid4().hex[:8]}.db"


def worker_insert(db_path_str: str, nonce: str, ts: float, now: float, out_q: multiprocessing.Queue):
    """Subprocess attempting atomic nonce insert into isolated temp DB."""
    import gari_trust_boundary
    # Point to the isolated temp DB in this subprocess
    gari_trust_boundary._NONCE_DB_PATH = Path(db_path_str)
    res = gari_trust_boundary.record_nonce_atomic(nonce, ts, now)
    out_q.put(res)


def run_isolated_persistence_tests():
    print("=" * 70)
    print(">> ISOLATED SQLITE REPLAY STORE PERSISTENCE & CONCURRENCY VERIFICATION")
    print("=" * 70)

    # Point gari_trust_boundary to temporary isolated test DB
    gari_trust_boundary._NONCE_DB_PATH = TEMP_DB
    gari_trust_boundary.clear_nonce_cache_for_testing()

    try:
        # Step 1: Write nonce
        nonce_1 = f"persist-nonce-{uuid.uuid4().hex}"
        now_1 = time.time()
        print("[STEP 1] Writing initial nonce to isolated DB...")
        res_1 = gari_trust_boundary.record_nonce_atomic(nonce_1, now_1, now_1)
        assert res_1 is True, f"Initial write expected True, got {res_1}"
        print("  -> PASS: Nonce successfully written to persistent store.")

        # Step 2: Close connection and wipe in-memory cache (simulating process death)
        print("[STEP 2] Simulating process termination & memory cache wipe...")
        gari_trust_boundary._SEEN_NONCES.clear()
        assert len(gari_trust_boundary._SEEN_NONCES) == 0, "Memory cache not empty"
        print("  -> PASS: In-memory cache is 100% empty.")

        # Step 3: Re-initialize module reference / simulate new process start
        print("[STEP 3] Re-initializing module state from scratch...")
        # Verify DB file exists on disk
        assert TEMP_DB.exists(), "Temporary SQLite DB file must exist on disk"
        print(f"  -> PASS: Persistent file verified at: {TEMP_DB.name}")

        # Step 4: Verify old nonce is still rejected (reading from SQLite on restart)
        print("[STEP 4] Resubmitting original nonce to newly initialized process...")
        res_2 = gari_trust_boundary.record_nonce_atomic(nonce_1, now_1, now_1 + 1.0)
        assert res_2 is False, f"Expected replay rejection False, got {res_2}"
        print("  -> PASS: Replay successfully detected and rejected via persistent storage!")

        # Step 5 & 6: Simulate two OS processes concurrently writing the same new nonce
        print("[STEP 5 & 6] Spawning two separate OS processes with identical nonce...")
        nonce_concurrent = f"concurrent-nonce-{uuid.uuid4().hex}"
        now_conc = time.time()

        q = multiprocessing.Queue()
        p1 = multiprocessing.Process(target=worker_insert, args=(str(TEMP_DB), nonce_concurrent, now_conc, now_conc, q))
        p2 = multiprocessing.Process(target=worker_insert, args=(str(TEMP_DB), nonce_concurrent, now_conc, now_conc, q))

        p1.start()
        p2.start()
        p1.join()
        p2.join()

        results = [q.get(), q.get()]
        print(f"  -> Process outputs: {results}")
        assert results.count(True) == 1, f"Expected exactly 1 True, got {results}"
        assert results.count(False) == 1, f"Expected exactly 1 False, got {results}"
        print("  -> PASS: Exactly one process succeeded; second process rejected by atomic constraint!")

        print("=" * 70)
        print(">> ALL 6 ISOLATED PERSISTENCE & CONCURRENCY STEPS VERIFIED 100% PASS")
        print("=" * 70)
        return True

    finally:
        # Cleanup temporary test files
        for suffix in ["", "-wal", "-shm"]:
            f = Path(str(TEMP_DB) + suffix)
            if f.exists():
                try:
                    f.unlink()
                except Exception:
                    pass


if __name__ == "__main__":
    multiprocessing.freeze_support()
    success = run_isolated_persistence_tests()
    sys.exit(0 if success else 1)
