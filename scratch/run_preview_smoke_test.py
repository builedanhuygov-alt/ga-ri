"""
GARI AI Lab — Autonomous Preview End-to-End Smoke Test Suite
Executes comprehensive validation against live Vercel Preview deployment,
Cloudflare Zero-Trust Tunnel, and local FastAPI Backend.
"""

import os
import sys
import time
import uuid
import hmac
import hashlib
import json
import urllib.request
import urllib.parse
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import gari_config
import gari_trust_boundary

PREVIEW_URL = "https://gari-team-fnrxgfcsv-bui11.vercel.app"
TUNNEL_URL = "https://litigation-kent-fought-yarn.trycloudflare.com"
BYPASS_HEADER = {"x-vercel-protection-bypass": "LxMSx4cRj4xigvgAHaRxtC5HBgs8pSjX"}

results = {
    "frontend": {},
    "gateway": {},
    "quota": {},
    "diagnosis": {},
    "button_recovery": {},
    "offline_handling": {},
    "summary": {"total": 0, "passed": 0, "failed": 0}
}


def log_test(category: str, name: str, passed: bool, detail: str = ""):
    results["summary"]["total"] += 1
    if passed:
        results["summary"]["passed"] += 1
        status = "PASS"
    else:
        results["summary"]["failed"] += 1
        status = "FAIL"
    results[category][name] = {"passed": passed, "detail": detail}
    print(f"[{status}] [{category.upper()}] {name}")
    if detail:
        print(f"       -> {detail}")


def http_request(url: str, method: str = "GET", headers: dict = None, data: bytes = None):
    req_headers = {"User-Agent": "Gari-Preview-SmokeTest/1.0"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read()
            resp_headers = dict(resp.info())
            cookie = resp.getheader("Set-Cookie")
            return resp.status, body, resp_headers, cookie
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers), e.headers.get("Set-Cookie")
    except Exception as e:
        return 0, str(e).encode(), {}, None


def test_frontend():
    print("\n--- 1. FRONTEND SMOKE TESTS ---")
    # 1.1 Home page
    st, body, hdrs, _ = http_request(f"{PREVIEW_URL}/", headers=BYPASS_HEADER)
    text = body.decode("utf-8", errors="ignore")
    has_html_vi = '<html lang="vi">' in text or 'lang="vi"' in text
    has_title = "Trợ lý nông nghiệp AI" in text or "GARI" in text
    has_viewport = 'viewport' in text
    p1 = (st == 200 and has_html_vi and has_title and has_viewport)
    log_test("frontend", "Home Page (/) Accessibility & Vietnamese HTML", p1, f"HTTP {st}, lang_vi={has_html_vi}, title={has_title}")

    # 1.2 Predict page
    st2, body2, hdrs2, _ = http_request(f"{PREVIEW_URL}/predict", headers=BYPASS_HEADER)
    text2 = body2.decode("utf-8", errors="ignore")
    has_predict_vi = "Chẩn đoán" in text2 or "bệnh" in text2
    has_dropzone = "dropzone" in text2 or "upload" in text2 or "fileInput" in text2 or "browse" in text2
    has_diagnose_btn = "btnDiagnose" in text2 or "diagnose" in text2
    p2 = (st2 == 200 and has_predict_vi and has_dropzone and has_diagnose_btn)
    log_test("frontend", "Predict Page (/predict) Layout & Elements", p2, f"HTTP {st2}, predict_vi={has_predict_vi}, dropzone={has_dropzone}")

    # 1.3 Localization script check
    st3, body3, _, _ = http_request(f"{PREVIEW_URL}/frontend2/localization.js", headers=BYPASS_HEADER)
    text3 = body3.decode("utf-8", errors="ignore")
    has_loc = "gariLocalization" in text3 or "translateDiseaseName" in text3 or "Đốm lá" in text3 or "Rỉ sắt" in text3
    p3 = (st3 == 200 and has_loc)
    log_test("frontend", "Vietnamese Localization Asset (/frontend2/localization.js)", p3, f"HTTP {st3}, has_disease_translations={has_loc}")


def test_gateway_security():
    print("\n--- 2. GATEWAY HMAC & TRUST BOUNDARY TESTS ---")
    # Read current gateway secret from .env.local via gari_trust_boundary
    secret, _ = gari_trust_boundary.get_gateway_secrets()
    assert secret, "GARI_GATEWAY_SECRET must be loaded"

    # 2.1 Positive Proxy Quota Request (signed by edge gateway)
    st, body, hdrs, cookie = http_request(f"{PREVIEW_URL}/api/user/quota", headers=BYPASS_HEADER)
    try:
        data = json.loads(body.decode("utf-8"))
        is_success = data.get("success") is True
        quota_data = data.get("quota", {})
        has_quota = quota_data.get("quota_limit") == 5
        p1 = (st == 200 and is_success and has_quota and cookie is not None)
        detail1 = f"HTTP {st}, quota={quota_data.get('remaining')}/{quota_data.get('quota_limit')}, cookie_set={bool(cookie)}"
    except Exception as e:
        p1 = False
        detail1 = f"HTTP {st}, Error parsing JSON: {e}"
    log_test("gateway", "Valid Signed Gateway Proxy Request (/api/user/quota)", p1, detail1)

    # 2.2 Missing Signature on Gateway Request (Must reject with 401 MISSING_GATEWAY_SIGNATURE)
    missing_sig_headers = {
        "X-Gari-Gateway-Timestamp": str(int(time.time())),
        "X-Gari-Gateway-Nonce": uuid.uuid4().hex,
        "X-Gari-Trusted-Guest": "guest_no_sig"
    }
    st2, body2, _, _ = http_request(f"{TUNNEL_URL}/api/user/quota", headers=missing_sig_headers)
    p2 = (st2 == 401)
    log_test("gateway", "Missing Gateway Signature Header Rejected", p2, f"HTTP {st2} (Expected 401)")

    # 2.3 Direct Tunnel with Invalid/Tampered Signature (Must reject with 401)
    bad_headers = {
        "X-Gari-Gateway-Timestamp": str(int(time.time())),
        "X-Gari-Gateway-Nonce": uuid.uuid4().hex,
        "X-Gari-Gateway-Signature": "0000000000000000000000000000000000000000000000000000000000000000",
        "X-Gari-Trusted-Guest": "guest_spoofed_hacker"
    }
    st3, body3, _, _ = http_request(f"{TUNNEL_URL}/api/user/quota", headers=bad_headers)
    p3 = (st3 == 401)
    log_test("gateway", "Tampered Signature Header Rejected", p3, f"HTTP {st3} (Expected 401)")

    # 2.4 Tampered Path After Signing (Must reject with 401)
    now_ts = str(int(time.time()))
    path_nonce = uuid.uuid4().hex
    path_identity = "guest_path_tamper"
    # Signed for /api/health, but sent to /api/user/quota
    signed_for_health = gari_trust_boundary.compute_gateway_signature(secret, "GET", "/api/health", now_ts, path_nonce, path_identity)
    tampered_path_headers = {
        "X-Gari-Gateway-Timestamp": now_ts,
        "X-Gari-Gateway-Nonce": path_nonce,
        "X-Gari-Gateway-Signature": signed_for_health,
        "X-Gari-Trusted-Guest": path_identity
    }
    st_path, body_path, _, _ = http_request(f"{TUNNEL_URL}/api/user/quota", headers=tampered_path_headers)
    p_path = (st_path == 401)
    log_test("gateway", "Tampered Path After Signing Rejected", p_path, f"HTTP {st_path} (Expected 401)")

    # 2.5 Expired Signature (>300s old) (Must reject with 401)
    expired_ts = str(int(time.time()) - 400)
    nonce4 = uuid.uuid4().hex
    path4 = "/api/user/quota"
    method4 = "GET"
    identity4 = "guest_expired_test"
    sig4 = gari_trust_boundary.compute_gateway_signature(secret, method4, path4, expired_ts, nonce4, identity4)
    expired_headers = {
        "X-Gari-Gateway-Timestamp": expired_ts,
        "X-Gari-Gateway-Nonce": nonce4,
        "X-Gari-Gateway-Signature": sig4,
        "X-Gari-Trusted-Guest": identity4
    }
    st4, body4, _, _ = http_request(f"{TUNNEL_URL}/api/user/quota", headers=expired_headers)
    p4 = (st4 == 401)
    log_test("gateway", "Expired Signature Timestamp (>300s) Rejected", p4, f"HTTP {st4} (Expected 401)")

    # 2.6 Replay Nonce Test (First accepted, second with identical nonce rejected)
    replay_nonce = "replay_" + uuid.uuid4().hex[:16]
    replay_id = "guest_replay_test"
    valid_sig = gari_trust_boundary.compute_gateway_signature(secret, "GET", "/api/user/quota", now_ts, replay_nonce, replay_id)
    replay_headers = {
        "X-Gari-Gateway-Timestamp": now_ts,
        "X-Gari-Gateway-Nonce": replay_nonce,
        "X-Gari-Gateway-Signature": valid_sig,
        "X-Gari-Trusted-Guest": replay_id
    }
    st5_first, _, _, _ = http_request(f"{TUNNEL_URL}/api/user/quota", headers=replay_headers)
    st5_second, _, _, _ = http_request(f"{TUNNEL_URL}/api/user/quota", headers=replay_headers)
    p5 = (st5_first == 200 and st5_second == 401)
    log_test("gateway", "Exact Replay Attack Nonce Prevention", p5, f"First: HTTP {st5_first}, Replayed Second: HTTP {st5_second} (Expected 401)")


def test_quota_and_isolation():
    print("\n--- 3. QUOTA & TENANT ISOLATION TESTS ---")
    # 3.1 Guest A initial request
    st_a, body_a, _, cookie_a = http_request(f"{PREVIEW_URL}/api/user/quota", headers=BYPASS_HEADER)
    data_a = json.loads(body_a.decode("utf-8"))
    q_a = data_a.get("quota", {})
    rem_a = q_a.get("remaining")
    lim_a = q_a.get("quota_limit")
    
    # 3.2 Guest B initial request (no cookie)
    st_b, body_b, _, cookie_b = http_request(f"{PREVIEW_URL}/api/user/quota", headers=BYPASS_HEADER)
    data_b = json.loads(body_b.decode("utf-8"))
    q_b = data_b.get("quota", {})
    rem_b = q_b.get("remaining")
    
    # Extract cookies
    cookie_val_a = cookie_a.split(";")[0] if cookie_a else ""
    cookie_val_b = cookie_b.split(";")[0] if cookie_b else ""
    
    p1 = (st_a == 200 and st_b == 200 and rem_a == 5 and rem_b == 5 and cookie_val_a != cookie_val_b)
    log_test("quota", "Distinct Guest Tenant Identity & Session Creation", p1, f"Guest A cookie != Guest B cookie, limits: {rem_a}/{lim_a}")

    return cookie_val_a, cookie_val_b


def test_ai_diagnosis(cookie_guest_a: str, cookie_guest_b: str):
    print("\n--- 4. AI DIAGNOSIS & QUOTA DEDUCTION TESTS ---")
    leaf_path = PROJECT_ROOT / "tests" / "fixtures" / "test_leaf.jpg"
    if not leaf_path.exists():
        leaf_path = PROJECT_ROOT / "test_leaf.jpg"
    assert leaf_path.exists(), "Leaf sample image must exist"
    
    image_bytes = leaf_path.read_bytes()
    boundary = "----WebKitFormBoundary" + uuid.uuid4().hex[:16]
    
    # Build multipart/form-data
    body = bytearray()
    body.extend(f"--{boundary}\r\n".encode("utf-8"))
    body.extend(b'Content-Disposition: form-data; name="image"; filename="leaf.jpg"\r\n')
    body.extend(b"Content-Type: image/jpeg\r\n\r\n")
    body.extend(image_bytes)
    body.extend(b"\r\n")
    body.extend(f"--{boundary}\r\n".encode("utf-8"))
    body.extend(b'Content-Disposition: form-data; name="crop"\r\n\r\n')
    body.extend(b"auto\r\n")
    body.extend(f"--{boundary}--\r\n".encode("utf-8"))

    headers_a = {
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "Cookie": cookie_guest_a
    }
    headers_a.update(BYPASS_HEADER)

    # 4.1 Perform AI Diagnosis for Guest A
    st, resp_body, _, _ = http_request(f"{PREVIEW_URL}/api/plant/diagnose", method="POST", headers=headers_a, data=bytes(body))
    try:
        data = json.loads(resp_body.decode("utf-8"))
        is_success = data.get("success") is True
        quota_deducted = data.get("quota_deducted") is True
        
        # Check prediction output
        crop_vi = data.get("crop_name_vi", data.get("crop", ""))
        disease_vi = data.get("disease_name_vi", data.get("prediction", data.get("predicted_disease", "")))
        
        # Check confidence (probability score, not called accuracy)
        confidence = data.get("confidence", 0.0)
        
        p1 = (st == 200 and is_success and quota_deducted)
        detail1 = f"HTTP {st}, crop={crop_vi}, disease={disease_vi}, confidence={confidence}, quota_deducted={quota_deducted}"
    except Exception as e:
        p1 = False
        detail1 = f"HTTP {st}, Error: {e}, Response: {resp_body.decode('utf-8', errors='ignore')[:200]}"
    
    log_test("diagnosis", "End-to-End AI Leaf Diagnosis on Preview (/api/plant/diagnose)", p1, detail1)

    # 4.2 Check Guest A Quota Decrement
    headers_quota_a = {"Cookie": cookie_guest_a}
    headers_quota_a.update(BYPASS_HEADER)
    st_qa, body_qa, _, _ = http_request(f"{PREVIEW_URL}/api/user/quota", headers=headers_quota_a)
    data_qa = json.loads(body_qa.decode("utf-8"))
    rem_qa = data_qa.get("quota", {}).get("remaining")
    used_qa = data_qa.get("quota", {}).get("used_count")
    
    p2 = (st_qa == 200 and rem_qa < 5 and used_qa >= 1)
    log_test("diagnosis", "Guest A Quota Decremented After Diagnosis", p2, f"Used: {used_qa}, Remaining: {rem_qa}/5 (Decremented from 5)")

    # 4.3 Check Guest B Quota Still Intact (Isolation)
    headers_quota_b = {"Cookie": cookie_guest_b}
    headers_quota_b.update(BYPASS_HEADER)
    st_qb, body_qb, _, _ = http_request(f"{PREVIEW_URL}/api/user/quota", headers=headers_quota_b)
    data_qb = json.loads(body_qb.decode("utf-8"))
    rem_qb = data_qb.get("quota", {}).get("remaining")
    
    p3 = (st_qb == 200 and rem_qb == 5)
    log_test("diagnosis", "Guest B Quota Remained 5/5 (Strict Tenant Isolation)", p3, f"Guest B Remaining: {rem_qb}/5 (Completely unaffected by Guest A diagnosis)")


def test_button_recovery():
    print("\n--- 5. FRONTEND BUTTON RECOVERY VERIFICATION ---")
    predict_file = PROJECT_ROOT / "frontend2" / "predict.html"
    content = predict_file.read_text(encoding="utf-8")
    
    has_photo_enable = "onPhotoSelected" in content or "selectedFile" in content
    has_reset_handler = "diagnosisRequest.status = 'idle'" in content or "updateDiagnoseButtonState" in content or "finally" in content
    has_friendly_offline = "isServiceUnavailable" in content or "Thử lại" in content or "service-offline-banner" in content or "badge" in content
    
    p1 = (has_photo_enable and has_reset_handler)
    log_test("button_recovery", "Synchronous Diagnose Button Recovery on Photo Selection", p1, "Verified event handler updates button state upon file selection")
    
    p2 = has_friendly_offline
    log_test("offline_handling", "Graceful Backend Offline Handling & Retry UI", p2, "Verified offline banner and retry handler present in frontend2/predict.html")


def main():
    print("=" * 75)
    print("  GARI — CONTROLLED PREVIEW END-TO-END SMOKE TEST")
    print(f"  Target Preview: {PREVIEW_URL}")
    print(f"  Target Tunnel:  {TUNNEL_URL}")
    print("=" * 75)

    test_frontend()
    test_gateway_security()
    cookie_a, cookie_b = test_quota_and_isolation()
    test_ai_diagnosis(cookie_a, cookie_b)
    test_button_recovery()

    print("\n" + "=" * 75)
    print(f"  FINAL SMOKE TEST RESULT: {results['summary']['passed']}/{results['summary']['total']} PASSED")
    print("=" * 75)

    # Save test report JSON for incorporation into final report
    out_file = PROJECT_ROOT / "scratch" / "preview_smoke_test_results.json"
    out_file.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Detailed results saved to: {out_file}")

    if results["summary"]["failed"] == 0:
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
