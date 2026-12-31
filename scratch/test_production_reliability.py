"""
GARI Phase 2.3 — Production Reliability & Edge Cases Test Suite (httpx version)
Tests:
1. Malformed image uploads (corrupt bytes, text file, empty file)
2. Non-leaf image validation gate
3. Unsupported crop parameter handling
4. High-concurrency load (5 parallel requests)
5. VIP model protection & role-based authorization
6. Fail-closed error contract verification
"""

import sys
import os
import time
import json
import asyncio
from pathlib import Path
import httpx

PROD_URL = "https://gari-team.vercel.app"
DIAGNOSE_ENDPOINT = f"{PROD_URL}/api/plant/diagnose"
HEALTH_ENDPOINT = f"{PROD_URL}/api/health"

TEST_LEAF = Path("test_leaf.jpg")
TEST_NON_LEAF = Path("scratch/test_non_leaf.jpg")

async def test_malformed_uploads(client: httpx.AsyncClient):
    print("\n--- Test 1: Malformed & Empty Uploads ---")
    results = []
    
    test_cases = [
        ("Empty Image Payload", b"", "empty.jpg", "image/jpeg"),
        ("Corrupt Binary File", os.urandom(512), "corrupt.jpg", "image/jpeg"),
        ("Plain Text pretending to be JPEG", b"THIS_IS_NOT_A_VALID_JPEG_IMAGE_HEADER", "fake.jpg", "image/jpeg"),
    ]
    
    for name, data_bytes, fname, ctype in test_cases:
        files = {"image": (fname, data_bytes, ctype)} if data_bytes else {}
        data = {"mode": "auto"}
        try:
            resp = await client.post(DIAGNOSE_ENDPOINT, data=data, files=files, timeout=12.0)
            status = resp.status_code
            passed = (status in (400, 422))
            body_preview = resp.text[:120]
            results.append({"name": name, "status": status, "passed": passed, "body": body_preview})
            print(f"  [{'PASS' if passed else 'FAIL'}] {name:<35} -> HTTP {status} ({body_preview})")
        except Exception as e:
            results.append({"name": name, "status": "ERROR", "passed": False, "error": str(e)})
            print(f"  [FAIL] {name:<35} -> Error: {e}")
            
    return results

async def test_non_leaf_gate(client: httpx.AsyncClient):
    print("\n--- Test 2: Non-Leaf Image Gate ---")
    if not TEST_NON_LEAF.exists():
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (300, 300), color=(70, 70, 70))
        d = ImageDraw.Draw(img)
        d.text((50, 140), "NON LEAF TEST", fill=(255, 255, 255))
        img.save(TEST_NON_LEAF)

    with open(TEST_NON_LEAF, "rb") as f:
        img_bytes = f.read()

    files = {"image": ("test_non_leaf.jpg", img_bytes, "image/jpeg")}
    data = {"mode": "auto"}
    
    resp = await client.post(DIAGNOSE_ENDPOINT, data=data, files=files, timeout=20.0)
    res_json = resp.json() if resp.status_code == 200 else {}
    val_status = (res_json.get("validation_status") or res_json.get("status") or "").lower()
    msg = res_json.get("message") or res_json.get("detail")
    passed = (resp.status_code == 200 and val_status in ("not_a_leaf", "uncertain", "image_quality_low")) or (resp.status_code in (400, 422))
    
    print(f"  [{'PASS' if passed else 'FAIL'}] Non-Leaf Gate: HTTP {resp.status_code}, validation_status='{val_status}'")
    print(f"         Gate message: {msg}")
    return {"passed": passed, "status_code": resp.status_code, "data": res_json}

async def test_unsupported_crop(client: httpx.AsyncClient):
    print("\n--- Test 3: Unsupported Crop Parameter ---")
    with open(TEST_LEAF, "rb") as f:
        img_bytes = f.read()

    files = {"image": ("leaf.jpg", img_bytes, "image/jpeg")}
    data = {"crop": "dragonfruit_unsupported", "mode": "manual"}
    
    resp = await client.post(DIAGNOSE_ENDPOINT, data=data, files=files, timeout=20.0)
    passed = (resp.status_code in (400, 422, 503))
    body = resp.text[:120]
    print(f"  [{'PASS' if passed else 'FAIL'}] Unsupported crop ('dragonfruit_unsupported') -> HTTP {resp.status_code} ({body})")
    return {"passed": passed, "status_code": resp.status_code, "body": body}

async def test_concurrency(client: httpx.AsyncClient, n=5):
    print(f"\n--- Test 4: Concurrency Load ({n} parallel valid requests) ---")
    from PIL import Image, ImageEnhance
    import io

    # Generate n valid distinct images (slight brightness tweak)
    base_img = Image.open(TEST_LEAF)
    img_byte_list = []
    for i in range(n):
        factor = 0.95 + (i * 0.02)
        enh = ImageEnhance.Brightness(base_img).enhance(factor)
        buf = io.BytesIO()
        enh.save(buf, format="JPEG", quality=90)
        img_byte_list.append(buf.getvalue())

    async def single_request(idx, img_bytes):
        headers = {"X-Request-Nonce": f"concurrency_test_{idx}_{time.time()}"}
        files = {"image": (f"leaf_{idx}.jpg", img_bytes, "image/jpeg")}
        data = {"mode": "auto"}
        t0 = time.perf_counter()
        resp = await client.post(DIAGNOSE_ENDPOINT, data=data, files=files, headers=headers, timeout=45.0)
        dur = round((time.perf_counter() - t0) * 1000, 2)
        res_json = resp.json() if resp.status_code == 200 else {}
        return {
            "idx": idx,
            "status": resp.status_code,
            "duration_ms": dur,
            "crop": res_json.get("crop"),
            "disease": res_json.get("prediction"),
            "confidence": res_json.get("confidence_percent")
        }

    t_batch_start = time.perf_counter()
    tasks = [single_request(i + 1, img_byte_list[i]) for i in range(n)]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    total_time_ms = round((time.perf_counter() - t_batch_start) * 1000, 2)

    all_200 = True
    for r in results:
        if isinstance(r, Exception):
            print(f"  [FAIL] Concurrent request error: {r}")
            all_200 = False
        else:
            print(f"  [+] Request #{r['idx']}: HTTP {r['status']} in {r['duration_ms']}ms | Crop={r['crop']} | Disease={r['disease']} ({r['confidence']}%)")
            if r['status'] != 200:
                all_200 = False

    valid_durs = [r['duration_ms'] for r in results if not isinstance(r, Exception)]
    avg_latency = sum(valid_durs) / len(valid_durs) if valid_durs else 0.0
    print(f"  => Concurrency Summary: {len(valid_durs)}/{n} completed in {total_time_ms}ms (Avg latency: {avg_latency:.2f}ms)")
    return {"passed": all_200, "total_time_ms": total_time_ms, "avg_latency_ms": avg_latency, "results": results}

async def test_vip_protection(client: httpx.AsyncClient):
    print("\n--- Test 5: VIP Model Access Protection ---")
    from PIL import Image
    import io
    base_img = Image.open(TEST_LEAF)
    buf = io.BytesIO()
    base_img.save(buf, format="PNG")
    png_bytes = buf.getvalue()

    files = {"image": ("vip_leaf.png", png_bytes, "image/png")}
    data = {"mode": "auto_pro"}
    
    resp = await client.post(DIAGNOSE_ENDPOINT, data=data, files=files, timeout=20.0)
    passed = (resp.status_code == 403)
    body = resp.text[:120]
    print(f"  [{'PASS' if passed else 'FAIL'}] Unentitled access to 'auto_pro' (VIP model) -> HTTP {resp.status_code} (Expected 403: {body})")
    return {"passed": passed, "status_code": resp.status_code, "detail": body}

async def run_all_reliability_tests():
    print("==================================================================")
    print(">> GARI PHASE 2.3 — PRODUCTION RELIABILITY & EDGE CASES AUDIT")
    print(f"   Target: {PROD_URL}")
    print("==================================================================")

    async with httpx.AsyncClient(headers={"User-Agent": "Gari-Reliability-Suite/2.0"}) as client:
        t1 = await test_malformed_uploads(client)
        t2 = await test_non_leaf_gate(client)
        t3 = await test_unsupported_crop(client)
        t4 = await test_concurrency(client, 5)
        t5 = await test_vip_protection(client)

    print("\n==================================================================")
    print(">> RELIABILITY AUDIT SUMMARY:")
    print(f"   1. Malformed Uploads:     {'PASS' if all(x['passed'] for x in t1) else 'FAIL'}")
    print(f"   2. Non-Leaf Gate:         {'PASS' if t2['passed'] else 'FAIL'}")
    print(f"   3. Unsupported Crop:      {'PASS' if t3['passed'] else 'FAIL'}")
    print(f"   4. Concurrency (5 calls): {'PASS' if t4['passed'] else 'FAIL'}")
    print(f"   5. VIP Model Guard:       {'PASS' if t5['passed'] else 'FAIL'}")
    print("==================================================================")

    out_file = Path("scratch/production_reliability_results.json")
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump({
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "target": PROD_URL,
            "test_1_malformed": t1,
            "test_2_non_leaf_gate": t2,
            "test_3_unsupported_crop": t3,
            "test_4_concurrency": t4,
            "test_5_vip_protection": t5
        }, f, indent=2, ensure_ascii=False)
    print(f"[+] Results saved to {out_file}")

if __name__ == "__main__":
    asyncio.run(run_all_reliability_tests())
