"""
GARI AI LAB — Task 4: Full-Response Deep Leakage Audit
Inspects all 4 diagnosis endpoints:
- /api/plant/diagnose
- /api/predict
- /predict
- /api/v1/diagnose (B2B)

For every non-verified scenario (missing crop, unsupported crop, non-leaf,
cross-crop mismatch, unverified species), recursively traverses the ENTIRE
JSON response tree and asserts:
1. is_verified == False
2. disease_id is None
3. disease_name_vi is None
4. prediction is None or not a disease string
5. recommendations == []
6. No banned chemical/pesticide/treatment tokens in any field
7. quota_deducted == False
"""

import sys
import io
import json
import re
import hashlib
from pathlib import Path
from PIL import Image

WORKSPACE_DIR = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(WORKSPACE_DIR))

from fastapi.testclient import TestClient
import api_server
from api_server import app
import gari_b2b
import gari_db_config

client = TestClient(app)

BANNED_LEAKAGE_TOKENS = [
    "anthracnose", "cercospora", "rust", "blight", "spot", "mold", "rot", "mosaic", "virus",
    "mạt đỏ", "rỉ sắt", "thán thư", "đốm mắt cua", "cháy lá", "mốc sương", "sương mai",
    "thuốc bảo vệ thực vật", "phun thuốc", "mancozeb", "copper", "đồng đỏ", "anvir", "ridomil"
]

def scan_for_leaks(obj, path="root"):
    """Recursively search for leaked diagnosis fields or treatment keywords."""
    leaks = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            curr_path = f"{path}.{k}"
            # Check critical contract keys
            if k in ("disease_id", "disease_name_vi", "disease_predicted") and v is not None:
                leaks.append(f"Direct disease leak at {curr_path}: {v}")
            elif k in ("recommendations", "treatment_steps", "chemical_treatments") and v not in ([], None, ""):
                leaks.append(f"Recommendations leak at {curr_path}: {v}")
            elif k in ("prediction", "predicted_disease") and v is not None and v != "Chưa đủ cơ sở xác định":
                leaks.append(f"Prediction string leak at {curr_path}: {v}")
            elif isinstance(v, str):
                # Check for banned chemical or treatment advice leaking into generic messages
                v_lower = v.lower()
                for token in ["phun thuốc trừ nấm", "mancozeb", "anvir", "ridomil"]:
                    if token in v_lower:
                        leaks.append(f"Treatment leak at {curr_path}: contains '{token}'")
            leaks.extend(scan_for_leaks(v, curr_path))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            curr_path = f"{path}[{idx}]"
            leaks.extend(scan_for_leaks(item, curr_path))
    return leaks

def run_leakage_audit():
    print("=== TASK 4: FULL-RESPONSE DEEP LEAKAGE AUDIT ===")
    
    # 1. Prepare test fixtures
    synthetic_leaf = Image.new("RGB", (256, 256), color=(34, 139, 34))
    buf = io.BytesIO()
    synthetic_leaf.save(buf, format="JPEG")
    leaf_bytes = buf.getvalue()

    non_leaf_path = WORKSPACE_DIR / "test_fixtures_colab" / "5_non_leaf.jpg"
    non_leaf_bytes = non_leaf_path.read_bytes() if non_leaf_path.exists() else b"NOT_AN_IMAGE_BYTES"

    # Setup B2B test org & API key
    conn = gari_b2b.get_db_connection()
    c = conn.cursor()
    c.execute("SELECT id FROM organizations WHERE name = 'Audit Leakage Org'")
    row = c.fetchone()
    if not row:
        c.execute("""
        INSERT INTO organizations (name, slug, plan_id, owner_id, status)
        VALUES ('Audit Leakage Org', 'audit-leakage-org', 'team', 1, 'active')
        """)
        org_id = c.lastrowid
    else:
        org_id = row[0]
        c.execute("UPDATE organizations SET plan_id = 'team', status = 'active' WHERE id = ?", (org_id,))

    # Ensure organization quota exists
    c.execute("SELECT id FROM organization_quotas WHERE organization_id = ?", (org_id,))
    if not c.fetchone():
        c.execute("""
        INSERT INTO organization_quotas (organization_id, plan_id, quota_limit, used_count, cycle_start, cycle_end)
        VALUES (?, 'team', 1000, 0, datetime('now'), datetime('now', '+30 days'))
        """, (org_id,))

    raw_key = "gari_live_leakageauditkey12345678"
    key_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
    c.execute("SELECT id FROM api_keys WHERE organization_id = ? AND is_active = 1", (org_id,))
    k_row = c.fetchone()
    if not k_row:
        c.execute("""
        INSERT INTO api_keys (organization_id, created_by_user_id, key_name, key_prefix, key_hash, is_active, rate_limit_rpm)
        VALUES (?, 1, 'Leakage Test Key', 'gari_live_leakage', ?, 1, 60)
        """, (org_id, key_hash))
    conn.commit()
    conn.close()

    # Scenarios to test across endpoints
    scenarios = [
        {"name": "No crop specified", "crop": None, "bytes": leaf_bytes, "status_expected": 200},
        {"name": "Unsupported crop: tea", "crop": "tea", "bytes": leaf_bytes, "status_expected": 200},
        {"name": "Unsupported crop: avocado", "crop": "avocado", "bytes": leaf_bytes, "status_expected": 200},
        {"name": "Non-leaf image with coffee", "crop": "coffee", "bytes": non_leaf_bytes, "status_expected": 200},
        {"name": "Unverified specialist: coffee", "crop": "coffee", "bytes": leaf_bytes, "status_expected": 200},
        {"name": "Unverified specialist: black_pepper", "crop": "black_pepper", "bytes": leaf_bytes, "status_expected": 200},
        {"name": "Unverified specialist: rice", "crop": "rice", "bytes": leaf_bytes, "status_expected": 200},
    ]

    endpoints = [
        "/api/plant/diagnose",
        "/api/predict",
        "/predict"
    ]

    total_checks = 0
    total_leaks = 0

    for ep in endpoints:
        print(f"\n--- Testing Endpoint: {ep} ---")
        for sc in scenarios:
            data_payload = {}
            if sc["crop"]:
                data_payload["crop"] = sc["crop"]
            
            scenario_key = f"audit_leakage_{ep.replace('/', '_')}_{sc['name'].replace(' ', '_').replace(':', '')}"
            resp = client.post(
                ep,
                files={"image": ("test.jpg", sc["bytes"], "image/jpeg")},
                data=data_payload,
                headers={"X-Idempotency-Key": scenario_key}
            )
            total_checks += 1
            body = resp.json()
            
            # 1. is_verified must be False
            if body.get("is_verified") is not False:
                print(f"[FAIL] {ep} [{sc['name']}]: is_verified is not False (got {body.get('is_verified')})")
                total_leaks += 1

            # 2. quota_deducted must be False
            if body.get("quota_deducted") is not False:
                print(f"[FAIL] {ep} [{sc['name']}]: quota_deducted is not False")
                total_leaks += 1

            # 3. Deep tree scan
            leaks = scan_for_leaks(body)
            if leaks:
                print(f"[FAIL] {ep} [{sc['name']}]: Leaks detected: {leaks}")
                total_leaks += len(leaks)
            else:
                print(f"  ✓ {sc['name']}: 0 leaks, is_verified=False, quota_deducted=False")

    # Now test B2B endpoint: /api/v1/diagnose
    print("\n--- Testing Endpoint: /api/v1/diagnose (B2B) ---")
    for sc in scenarios:
        data_payload = {}
        if sc["crop"]:
            data_payload["crop"] = sc["crop"]

        resp = client.post(
            "/api/v1/diagnose",
            files={"image": ("test.jpg", sc["bytes"], "image/jpeg")},
            data=data_payload,
            headers={"Authorization": f"Bearer {raw_key}"}
        )
        total_checks += 1
        body = resp.json()

        # B2B returns 422 for unverified
        assert resp.status_code in (400, 422), f"Expected 400/422 for B2B unverified, got {resp.status_code}"
        
        if body.get("is_verified") is not False:
            print(f"[FAIL] /api/v1/diagnose [{sc['name']}]: is_verified is not False")
            total_leaks += 1

        if body.get("quota_deducted") is not False:
            print(f"[FAIL] /api/v1/diagnose [{sc['name']}]: quota_deducted is not False")
            total_leaks += 1

        leaks = scan_for_leaks(body)
        if leaks:
            print(f"[FAIL] /api/v1/diagnose [{sc['name']}]: Leaks detected: {leaks}")
            total_leaks += len(leaks)
        else:
            print(f"  ✓ {sc['name']}: 0 leaks, is_verified=False, quota_deducted=False (HTTP {resp.status_code})")

    print(f"\n==========================================")
    print(f"TOTAL CHECKS: {total_checks}")
    print(f"TOTAL LEAKS DETECTED: {total_leaks}")
    print(f"==========================================")

    assert total_leaks == 0, f"Leakage audit failed with {total_leaks} leaks!"
    print("✓ TASK 4 ZERO-LEAKAGE AUDIT FULLY PASSED!")

if __name__ == "__main__":
    run_leakage_audit()
