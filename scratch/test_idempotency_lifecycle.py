import os
import sys
import time

sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import gari_idempotency

print("Testing gari_idempotency lifecycle...")

k1 = f"test_user_1:key:sample_req_1_{int(time.time())}"

# 1. First attempt -> NEW
s1, r1 = gari_idempotency.begin_or_get_idempotency(k1, "test_user_1", user_id=1, request_hash="hash1")
assert s1 == "NEW" and r1 is None, f"Expected NEW, got {s1}"
print("  -> [PASS] First request registered as NEW")

# 2. Immediate second attempt -> IN_PROGRESS
s2, r2 = gari_idempotency.begin_or_get_idempotency(k1, "test_user_1", user_id=1, request_hash="hash1")
assert s2 == "IN_PROGRESS" and r2 is None, f"Expected IN_PROGRESS, got {s2}"
print("  -> [PASS] Concurrent duplicate request caught as IN_PROGRESS")

# 3. Complete the request
mock_response = {
    "success": True,
    "class_id": "rust",
    "confidence": 0.98,
    "quota": {"remaining": 4, "used_count": 1}
}
gari_idempotency.complete_idempotency(k1, mock_response, quota_deducted=True)
rec = gari_idempotency.get_idempotency_record(k1)
assert rec["status"] == "COMPLETED"
assert rec["quota_deducted"] == 1
print("  -> [PASS] Request marked as COMPLETED with persisted response")

# 4. Third attempt (Retry) -> COMPLETED with cached response
s3, r3 = gari_idempotency.begin_or_get_idempotency(k1, "test_user_1", user_id=1, request_hash="hash1")
assert s3 == "COMPLETED" and r3 == mock_response, f"Expected COMPLETED with cached response, got {s3}, {r3}"
print("  -> [PASS] Retry returns exact cached response")

# 5. User 2 with same raw key -> isolated namespacing
raw_k = "duplicate_raw_key_across_users"
k_user1 = gari_idempotency.resolve_idempotency_key("user_10", raw_key=raw_k)
k_user2 = gari_idempotency.resolve_idempotency_key("user_20", raw_key=raw_k)
assert k_user1 != k_user2, f"Keys must be distinct: {k_user1} vs {k_user2}"
s_u1, _ = gari_idempotency.begin_or_get_idempotency(k_user1, "user_10", user_id=10)
s_u2, _ = gari_idempotency.begin_or_get_idempotency(k_user2, "user_20", user_id=20)
assert s_u1 == "NEW" and s_u2 == "NEW"
print("  -> [PASS] Cross-user namespacing verified: two users with same raw key do not collide")

print("ALL IDEMPOTENCY UNIT TESTS PASSED 100%!")
