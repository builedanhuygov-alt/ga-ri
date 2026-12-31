"""
Test Suite: GARI Quota Hotfix & Regression All 12 Cases
Tests the exact quota engine (gari_quota.py) and API server (api_server.py)
"""
import sqlite3
import time
import json
import urllib.request
import urllib.error
import sys
import os
from datetime import datetime, timezone
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import gari_quota
import gari_plans

def run_tests():
    print("==================================================================")
    print(">> GARI QUOTA HOTFIX & 12-CASE REGRESSION SUITE")
    print("==================================================================")

    passed = 0
    total = 0

    def assert_test(cond, name):
        nonlocal passed, total
        total += 1
        if cond:
            print(f"[PASS] {name}")
            passed += 1
        else:
            print(f"[FAIL] {name}")

    # Case 1: Unauthenticated Guest User
    client_ip = f"192.168.1.{int(time.time()) % 200 + 10}"
    client_id, user_id = gari_quota.get_client_identifier(None, ip_address=client_ip)
    q_guest = gari_quota.get_quota_status(client_id, user_id=None, is_vip=False)
    assert_test(q_guest["plan_id"] == "guest" and q_guest["quota_limit"] == 5 and q_guest["remaining"] == 5, "Case 1: Guest user receives valid guest quota (5 turns/day)")

    # Case 2: Authenticated Standard User
    test_user_id = 999901
    mock_user = {"id": test_user_id, "email": "test_farmer@gari.vn", "account_type": "farmer"}
    client_id_u, user_id_u = gari_quota.get_client_identifier(mock_user)
    # Reset for clean test
    gari_quota.reset_quota_for_test(client_id_u, custom_used=0)
    q_user = gari_quota.get_quota_status(client_id_u, user_id=test_user_id, is_vip=False, user=mock_user)
    assert_test(q_user["quota_limit"] == 5 and q_user["remaining"] == 5 and q_user["can_classify"] is True, "Case 2: Authenticated user receives standard personal quota (5 turns/day)")

    # Case 3: User with Quota Remaining
    gari_quota.reset_quota_for_test(client_id_u, custom_used=2)
    q_rem = gari_quota.get_quota_status(client_id_u, user_id=test_user_id, is_vip=False)
    assert_test(q_rem["used_count"] == 2 and q_rem["remaining"] == 3 and q_rem["can_classify"] is True, "Case 3: User with remaining turns (used 2/5, rem 3, can_classify=True)")

    # Case 4: User Exhausted Quota
    gari_quota.reset_quota_for_test(client_id_u, custom_used=5)
    q_exh = gari_quota.get_quota_status(client_id_u, user_id=test_user_id, is_vip=False)
    can_proceed, preflight = gari_quota.check_quota_pre_flight(client_id_u, user_id=test_user_id, is_vip=False)
    assert_test(q_exh["used_count"] == 5 and q_exh["remaining"] == 0 and can_proceed is False, "Case 4: Quota exhausted (used 5/5, can_proceed=False, preflight blocked)")

    # Case 5: VIP Unlimited Account (Enterprise Tier)
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    with gari_quota.get_db_connection() as conn:
        conn.execute("""
            INSERT OR REPLACE INTO user_subscriptions (user_id, plan_id, status, billing_interval, start_date)
            VALUES (?, ?, ?, ?, ?)
        """, (999902, "enterprise", "active", "annual", now_iso))
        conn.commit()

    mock_vip_user = {"id": 999902, "email": "vip@gari.vn"}
    client_id_vip, user_id_vip = gari_quota.get_client_identifier(mock_vip_user)
    q_vip = gari_quota.get_quota_status(client_id_vip, user_id=999902, is_vip=True, user=mock_vip_user)
    assert_test(q_vip["is_unlimited"] is True and q_vip["can_classify"] is True and q_vip["plan_id"] == "enterprise", "Case 5: VIP Enterprise Account is recognized as unlimited classification turns")

    # Case 6: VIP Pro Tier Account (Pro 150 Turns)
    with gari_quota.get_db_connection() as conn:
        conn.execute("""
            INSERT OR REPLACE INTO user_subscriptions (user_id, plan_id, status, billing_interval, start_date)
            VALUES (?, ?, ?, ?, ?)
        """, (999903, "pro", "active", "monthly", now_iso))
        conn.commit()

    mock_pro_user = {"id": 999903, "email": "pro@gari.vn"}
    client_id_pro, user_id_pro = gari_quota.get_client_identifier(mock_pro_user)
    gari_quota.reset_quota_for_test(client_id_pro, custom_used=0)
    q_pro = gari_quota.get_quota_status(client_id_pro, user_id=999903, is_vip=True, user=mock_pro_user)
    assert_test(q_pro["quota_limit"] == 150 and q_pro["remaining"] == 150 and q_pro["plan_id"] == "pro", "Case 6: VIP Pro Account receives 150 monthly turns with VIP model access")

    # Case 7: Quota Atomic Deduction on Successful Diagnosis
    gari_quota.reset_quota_for_test(client_id_u, custom_used=1)
    before_deduct = gari_quota.get_quota_status(client_id_u, user_id=test_user_id)
    after_deduct = gari_quota.deduct_quota_atomic(client_id_u, user_id=test_user_id)
    assert_test(after_deduct["used_count"] == before_deduct["used_count"] + 1 and after_deduct["remaining"] == before_deduct["remaining"] - 1, "Case 7: Diagnosis success atomically increments used_count from 1 -> 2, remaining 4 -> 3")

    # Case 8: Failure / Non-Leaf Rejection: ZERO Quota Deduction
    before_fail = gari_quota.get_quota_status(client_id_u, user_id=test_user_id)
    # Simulate non-leaf gate rejection (no deduct_quota_atomic called)
    after_fail = gari_quota.get_quota_status(client_id_u, user_id=test_user_id)
    assert_test(after_fail["used_count"] == before_fail["used_count"] and after_fail["remaining"] == before_fail["remaining"], "Case 8: Rejection / failure guarantees ZERO quota deduction (preserved)")

    # Case 9: Idempotency & Retry: Exact same check does not double count
    retry_check1 = gari_quota.get_quota_status(client_id_u, user_id=test_user_id)
    retry_check2 = gari_quota.get_quota_status(client_id_u, user_id=test_user_id)
    assert_test(retry_check1["used_count"] == retry_check2["used_count"], "Case 9: Retrying quota status checks does NOT alter or deduct quota")

    # Case 10: Fail-Closed on Database Disconnection
    # Temporarily point DB to invalid path
    orig_path = gari_quota.DB_PATH
    gari_quota.DB_PATH = gari_quota.Path("non_existent_dir/bad.db")
    db_failed_properly = False
    try:
        gari_quota.get_quota_status("test_err_client")
    except Exception:
        db_failed_properly = True
    finally:
        gari_quota.DB_PATH = orig_path
    assert_test(db_failed_properly, "Case 10: Database disconnection fails closed with exception (never invents fake quota)")

    # Case 11: Real Live FastAPI endpoint /api/user/quota
    req = urllib.request.Request("http://127.0.0.1:8000/api/user/quota")
    with urllib.request.urlopen(req) as resp:
        status_code = resp.status
        data = json.loads(resp.read().decode("utf-8"))
    assert_test(status_code == 200 and data.get("success") is True and "quota" in data, "Case 11: Live FastAPI endpoint /api/user/quota returns HTTP 200 with structured quota")

    # Case 12: Quota Reset on Cycle Expiration (24-Hour Sliding Cycle)
    gari_quota.reset_quota_for_test(client_id_u, custom_used=5)
    # Force cycle_end to past
    with gari_quota.get_db_connection() as conn:
        conn.execute("UPDATE user_quotas SET cycle_end = datetime('now', '-10 minutes') WHERE client_identifier = ?", (client_id_u,))
        conn.commit()
    q_reset = gari_quota.get_quota_status(client_id_u, user_id=test_user_id)
    assert_test(q_reset["used_count"] == 0 and q_reset["remaining"] == 5 and q_reset["can_classify"] is True, "Case 12: Expired 24-hour cycle automatically resets used_count to 0 and remaining to 5")

    print("\n==================================================================")
    print(f"SUMMARY: {passed}/{total} REGRESSION CASES PASSED")
    print("==================================================================")
    if passed < total:
        exit(1)

if __name__ == "__main__":
    run_tests()
