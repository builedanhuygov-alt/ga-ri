"""
GARI AI LAB — Task 2: Sanitizer Deep Audit Test Suite
Tests all adversarial payloads, nested structures, legacy schemas, and state inconsistency edge cases.
"""

import sys
from pathlib import Path
WORKSPACE_DIR = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(WORKSPACE_DIR))

from api_server import sanitize_diagnosis_response
from gari_inference_engine import (
    STATE_DIAGNOSIS_AVAILABLE,
    STATE_DIAGNOSIS_UNCERTAIN,
    STATE_CROP_MISMATCH_SUSPECTED,
    STATE_CROP_MISMATCH_UNVERIFIED,
    STATE_IMAGE_QUALITY_LOW
)

def test_sanitizer_cases():
    print("=== TASK 2: SANITIZER DEEP AUDIT ===")
    
    # 1. Payload with disease, disease_name, predicted_disease
    p1 = {
        "success": True,
        "is_verified": False,
        "validation_state": STATE_CROP_MISMATCH_UNVERIFIED,
        "disease": "Early Blight",
        "disease_name": "Early Blight",
        "predicted_disease": "Bệnh đốm sớm",
        "disease_id": "tomato_early_blight",
        "disease_name_vi": "Bệnh đốm sớm",
        "prediction": "Early Blight"
    }
    s1 = sanitize_diagnosis_response(p1)
    assert s1["is_verified"] is False
    assert s1["disease_id"] is None
    assert s1.get("disease") is None
    assert s1.get("disease_name") is None
    assert s1.get("predicted_disease") is None
    assert s1["disease_name_vi"] is None
    assert s1["prediction"] is None
    print("✓ Test 1 PASSED: disease, disease_name, predicted_disease, prediction, disease_id nulled.")

    # 2. Payload with treatment, chemical, pesticide, recommendations
    p2 = {
        "success": True,
        "is_verified": False,
        "validation_state": STATE_CROP_MISMATCH_UNVERIFIED,
        "treatment": "Phun thuốc diệt nấm",
        "chemical": "Mancozeb 80WP",
        "pesticide": "Ridomil Gold",
        "recommendations": ["Cắt tỉa cành", "Phun thuốc"],
        "symptoms": ["Lá có đốm nâu"],
        "causes": ["Nấm Alternaria"]
    }
    s2 = sanitize_diagnosis_response(p2)
    assert s2["recommendations"] == []
    assert s2["symptoms"] == []
    assert s2["causes"] == []
    assert s2.get("treatment") is None
    assert s2.get("chemical") is None
    assert s2.get("pesticide") is None
    print("✓ Test 2 PASSED: treatment, chemical, pesticide, recommendations, symptoms, causes purged.")

    # 3. Deeply nested result, diagnosis, data
    p3 = {
        "success": False,
        "is_verified": False,
        "validation_state": STATE_CROP_MISMATCH_UNVERIFIED,
        "diagnosis": {
            "disease_id": "rust_01",
            "prediction": "Rust",
            "confidence": 0.99,
            "treatment": "Copper sulfate"
        },
        "result": {
            "disease": "Rust",
            "recommendations": ["Spray copper"]
        },
        "data": {
            "predicted_disease": "Rust",
            "chemicals": ["Mancozeb"]
        }
    }
    s3 = sanitize_diagnosis_response(p3)
    assert s3["diagnosis"]["disease_id"] is None
    assert s3["diagnosis"]["prediction"] is None
    assert s3["diagnosis"]["confidence"] == 0.0
    assert s3["result"]["disease"] is None
    assert s3["result"]["recommendations"] == []
    assert s3["data"]["predicted_disease"] is None
    assert s3["data"]["chemicals"] == []
    print("✓ Test 3 PASSED: Deeply nested objects (diagnosis, result, data) recursively sanitized.")

    # 4. Deep top_predictions object
    p4 = {
        "success": True,
        "is_verified": False,
        "validation_state": STATE_CROP_MISMATCH_UNVERIFIED,
        "top_predictions": [
            {"class_id": "rust", "score": 0.85, "disease_name": "Rust"},
            {"class_id": "blight", "score": 0.15, "disease_name": "Blight"}
        ]
    }
    s4 = sanitize_diagnosis_response(p4)
    assert s4["top_predictions"] == []
    print("✓ Test 4 PASSED: top_predictions emptied on unverified.")

    # 5. Legacy response completely missing is_verified
    p5 = {
        "success": True,
        "disease_id": "cercospora",
        "recommendations": ["Thuốc trừ sâu"]
    }
    s5 = sanitize_diagnosis_response(p5)
    assert s5["is_verified"] is False
    assert s5["disease_id"] is None
    assert s5["recommendations"] == []
    assert s5["validation_state"] == STATE_CROP_MISMATCH_UNVERIFIED
    print("✓ Test 5 PASSED: Missing is_verified safely defaulted to False and CROP_MISMATCH_UNVERIFIED.")

    # 6. is_verified=true but validation_state is invalid/rejection state (e.g. CROP_MISMATCH_SUSPECTED or IMAGE_QUALITY_LOW)
    p6a = {
        "success": True,
        "is_verified": True,
        "validation_state": STATE_CROP_MISMATCH_SUSPECTED,
        "disease_id": "potato_blight",
        "recommendations": ["Phun thuốc"]
    }
    s6a = sanitize_diagnosis_response(p6a)
    assert s6a["is_verified"] is False, "Single boolean must NOT bypass invalid validation_state"
    assert s6a["disease_id"] is None
    assert s6a["recommendations"] == []
    assert s6a["validation_state"] == STATE_CROP_MISMATCH_SUSPECTED

    p6b = {
        "success": True,
        "is_verified": True,
        "validation_state": STATE_IMAGE_QUALITY_LOW,
        "disease_id": "potato_blight"
    }
    s6b = sanitize_diagnosis_response(p6b)
    assert s6b["is_verified"] is False
    assert s6b["disease_id"] is None
    assert s6b["validation_state"] == STATE_IMAGE_QUALITY_LOW
    print("✓ Test 6 PASSED: is_verified=True with invalid validation_state rejected and sanitized.")

    # 7. is_verified=false but validation_state is DIAGNOSIS_AVAILABLE
    p7 = {
        "success": True,
        "is_verified": False,
        "validation_state": STATE_DIAGNOSIS_AVAILABLE,
        "disease_id": "potato_blight",
        "confidence": 0.95
    }
    s7 = sanitize_diagnosis_response(p7)
    assert s7["is_verified"] is False
    assert s7["validation_state"] == STATE_CROP_MISMATCH_UNVERIFIED, f"State was not demoted: {s7['validation_state']}"
    assert s7["disease_id"] is None
    assert s7["confidence"] == 0.0
    print("✓ Test 7 PASSED: is_verified=False with DIAGNOSIS_AVAILABLE demoted to CROP_MISMATCH_UNVERIFIED.")

    # 8. Cached response with old clinical fields and replay tokens
    p8 = {
        "idempotent_replay": True,
        "idempotency_key": "old_cache_key",
        "fencing_token": 1,
        "is_verified": False,
        "validation_state": STATE_CROP_MISMATCH_UNVERIFIED,
        "disease_id": "legacy_disease",
        "recommendations": ["legacy_spray"],
        "quota_deducted": True # should be forced to False on unverified
    }
    s8 = sanitize_diagnosis_response(p8)
    assert s8["idempotent_replay"] is True
    assert s8["idempotency_key"] == "old_cache_key"
    assert s8["fencing_token"] == 1
    assert s8["is_verified"] is False
    assert s8["disease_id"] is None
    assert s8["recommendations"] == []
    assert s8["quota_deducted"] is False
    print("✓ Test 8 PASSED: Cached response preserved replay metadata while stripping clinical fields & resetting quota_deducted.")

    print("\nALL 8 SANITIZER DEEP AUDIT TESTS PASSED!")

if __name__ == "__main__":
    test_sanitizer_cases()
