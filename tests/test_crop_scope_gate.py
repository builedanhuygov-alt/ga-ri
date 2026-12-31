"""
GARI AI LAB — Comprehensive Test Suite for Crop Scope Gate & Safe Model Routing
Verifies strict botanical taxonomy, specialist model routing, 8-state lifecycle,
and zero quota deduction on validation/scope rejections.
"""

import io
import os
import sys
from pathlib import Path
import numpy as np
from PIL import Image
from fastapi.testclient import TestClient

# Ensure workspace root is in sys.path
WORKSPACE_DIR = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(WORKSPACE_DIR))

import gari_crop_registry
from gari_crop_registry import (
    CANONICAL_CROPS,
    resolve_canonical_crop,
    STATE_NOT_A_LEAF,
    STATE_IMAGE_QUALITY_LOW,
    STATE_CROP_UNCONFIRMED,
    STATE_UNSUPPORTED_CROP,
    STATE_MODEL_UNAVAILABLE,
    STATE_CROP_MISMATCH_SUSPECTED,
    STATE_CROP_MISMATCH_UNVERIFIED,
    STATE_DIAGNOSIS_UNCERTAIN,
    STATE_DIAGNOSIS_AVAILABLE,
)
from gari_inference_engine import engine, GariInferenceEngine

# Fixture paths
COFFEE_IMG_PATH = WORKSPACE_DIR / "data" / "field_dataset" / "images" / "field_1793374087037_1a78f2_coffee.jpg"
NON_LEAF_IMG_PATH = WORKSPACE_DIR / "test_fixtures_colab" / "5_non_leaf.jpg"
BLURRY_IMG_PATH = WORKSPACE_DIR / "test_fixtures_colab" / "9_blurry_leaf.jpg"
LOW_LIGHT_IMG_PATH = WORKSPACE_DIR / "test_fixtures_colab" / "10_low_light_leaf.jpg"
TEST_LEAF_PATH = WORKSPACE_DIR / "test_fixtures_colab" / "test_leaf.jpg"
TOMATO_IMG_PATH = WORKSPACE_DIR / "test_fixtures_colab" / "tomato_early_blight.jpg"
PEPPER_IMG_PATH = WORKSPACE_DIR / "test_fixtures_colab" / "pepper_bacterial_spot.jpg"


def get_sample_leaf() -> Image.Image:
    if TEST_LEAF_PATH.exists():
        return Image.open(TEST_LEAF_PATH).convert("RGB")
    if COFFEE_IMG_PATH.exists():
        return Image.open(COFFEE_IMG_PATH).convert("RGB")
    # Clean synthetic leaf (healthy green patch)
    return Image.new("RGB", (224, 224), color=(34, 139, 34))


# =============================================================================
# TEST CASE 1: No crop selected
# =============================================================================
def test_case_01_no_crop_selected():
    """Omitting crop must return CROP_UNCONFIRMED with zero quota and never call Model tong."""
    img = get_sample_leaf()
    res = engine.predict(img, crop_id=None)
    assert res["success"] is False
    assert res["status"] == "crop_unconfirmed"
    assert res["validation_state"] == STATE_CROP_UNCONFIRMED
    assert res["quota_deducted"] is False
    assert "chọn loại cây trồng" in res["message"].lower()


# =============================================================================
# TEST CASE 2: Select Coffee
# =============================================================================
def test_case_02_crop_coffee():
    """Selecting Coffee must strictly route to models/Coffee (ConvNeXt-Small)."""
    img = get_sample_leaf()
    res = engine.predict(img, crop_id="coffee")
    assert res["crop_id"] == "coffee"
    assert "Coffee" in res["model_id"]
    assert res["validation_state"] in (STATE_DIAGNOSIS_AVAILABLE, STATE_DIAGNOSIS_UNCERTAIN, STATE_CROP_MISMATCH_UNVERIFIED)
    assert "Model tong" not in res["model_id"]


# =============================================================================
# TEST CASE 3: Select Black Pepper
# =============================================================================
def test_case_03_crop_black_pepper():
    """Selecting Black Pepper must strictly route to models/Black_Pepper (ConvNeXt-Small)."""
    img = get_sample_leaf()
    res = engine.predict(img, crop_id="black_pepper")
    assert res["crop_id"] == "black_pepper"
    assert "Black_Pepper" in res["model_id"]
    assert "Model tong" not in res["model_id"]
    assert res["validation_state"] in (STATE_DIAGNOSIS_AVAILABLE, STATE_DIAGNOSIS_UNCERTAIN, STATE_CROP_MISMATCH_UNVERIFIED, STATE_CROP_MISMATCH_SUSPECTED)


# =============================================================================
# TEST CASE 4: Select Rice
# =============================================================================
def test_case_04_crop_rice():
    """Selecting Rice must strictly route to models/Rice (ConvNeXt-Small)."""
    if COFFEE_IMG_PATH.exists():
        img = Image.open(COFFEE_IMG_PATH).convert("RGB").crop((0, 0, 100, 250))
    else:
        img = get_sample_leaf()
    res = engine.predict(img, crop_id="rice")
    assert res["crop_id"] == "rice"
    assert "Rice" in str(res["model_id"])
    assert "Model tong" not in str(res["model_id"])
    assert res["validation_state"] in (STATE_DIAGNOSIS_AVAILABLE, STATE_DIAGNOSIS_UNCERTAIN, STATE_CROP_MISMATCH_UNVERIFIED)


# =============================================================================
# TEST CASE 5: Select Durian
# =============================================================================
def test_case_05_crop_durian():
    """Selecting Durian must return UNSUPPORTED_CROP with zero quota, without falling back to Model tong."""
    img = get_sample_leaf()
    res = engine.predict(img, crop_id="durian")
    assert res["success"] is False
    assert res["status"] == "unsupported_crop"
    assert res["validation_state"] == STATE_UNSUPPORTED_CROP
    assert res["quota_deducted"] is False
    assert res["crop_id"] == "durian"
    assert res["model_id"] is None


# =============================================================================
# TEST CASE 6: Select Tomato
# =============================================================================
def test_case_06_crop_tomato():
    """Selecting Tomato must strictly route to models/Tomato (ConvNeXt-Small)."""
    if TOMATO_IMG_PATH.exists():
        img = Image.open(TOMATO_IMG_PATH)
    else:
        img = get_sample_leaf()
    res = engine.predict(img, crop_id="tomato")
    assert res["crop_id"] == "tomato"
    assert "Tomato" in res["model_id"]
    assert res["validation_state"] in (STATE_DIAGNOSIS_AVAILABLE, STATE_DIAGNOSIS_UNCERTAIN)


# =============================================================================
# TEST CASE 7: Select Chili (Hot chili)
# =============================================================================
def test_case_07_crop_chili():
    """Selecting Chili must return UNSUPPORTED_CROP with zero quota (not silently routed to bell pepper)."""
    img = get_sample_leaf()
    res = engine.predict(img, crop_id="chili")
    assert res["success"] is False
    assert res["status"] == "unsupported_crop"
    assert res["validation_state"] == STATE_UNSUPPORTED_CROP
    assert res["quota_deducted"] is False
    assert "ớt chuông" in res["message"].lower() or "ớt cay" in res["message"].lower()


# =============================================================================
# TEST CASE 8: Select Maize
# =============================================================================
def test_case_08_crop_maize():
    """Selecting Maize must strictly route to models/Maize (ConvNeXt-Small)."""
    img = get_sample_leaf()
    res = engine.predict(img, crop_id="maize")
    assert res["crop_id"] == "maize"
    assert "Maize" in str(res["model_id"])
    assert res["validation_state"] in (STATE_DIAGNOSIS_AVAILABLE, STATE_DIAGNOSIS_UNCERTAIN, STATE_CROP_MISMATCH_SUSPECTED, STATE_CROP_MISMATCH_UNVERIFIED)


# =============================================================================
# TEST CASE 9: Non-leaf image
# =============================================================================
def test_case_09_non_leaf_image():
    """Non-leaf image must be rejected at Leaf Gate with zero quota deduction."""
    if NON_LEAF_IMG_PATH.exists():
        img = Image.open(NON_LEAF_IMG_PATH).convert("RGB")
    else:
        # Synthetic non-leaf: Solid grey / blue rectangle
        img = Image.new("RGB", (224, 224), color=(30, 30, 200))

    res = engine.predict(img, crop_id="coffee")
    assert res["success"] is False
    assert res["status"] == "not_a_leaf"
    assert res["validation_state"] == STATE_NOT_A_LEAF
    assert res["quota_deducted"] is False


# =============================================================================
# TEST CASE 10: Blurry or Low-light image
# =============================================================================
def test_case_10_low_light_or_blurry_image():
    """Extremely low quality images must return IMAGE_QUALITY_LOW with zero quota."""
    if LOW_LIGHT_IMG_PATH.exists():
        img = Image.open(LOW_LIGHT_IMG_PATH).convert("RGB")
    elif BLURRY_IMG_PATH.exists():
        img = Image.open(BLURRY_IMG_PATH).convert("RGB")
    else:
        # Near black image
        img = Image.new("RGB", (224, 224), color=(5, 5, 5))

    res = engine.predict(img, crop_id="coffee")
    assert res["success"] is False
    assert res["status"] in ("image_quality_low", "not_a_leaf")
    assert res["quota_deducted"] is False


# =============================================================================
# TEST CASE 11: Missing specialist checkpoint
# =============================================================================
def test_case_11_missing_specialist_checkpoint(monkeypatch=None):
    """When a specialist model checkpoint is missing, return MODEL_UNAVAILABLE with zero quota."""
    img = get_sample_leaf()
    original_models_dir = engine.models_dir
    temp_empty_dir = WORKSPACE_DIR / "database" / "_temp_empty_models"
    temp_empty_dir.mkdir(parents=True, exist_ok=True)
    engine.models_dir = temp_empty_dir

    try:
        res = engine.predict(img, crop_id="coffee")
        assert res["success"] is False
        assert res["status"] == "model_unavailable"
        assert res["validation_state"] == STATE_MODEL_UNAVAILABLE
        assert res["quota_deducted"] is False
    finally:
        engine.models_dir = original_models_dir
        if temp_empty_dir.exists():
            try:
                temp_empty_dir.rmdir()
            except Exception:
                pass


# =============================================================================
# TEST CASE 12: Invalid crop ID
# =============================================================================
def test_case_12_invalid_crop_id():
    """Unrecognized or arbitrary crop ID must return CROP_UNCONFIRMED with zero quota."""
    img = get_sample_leaf()
    res = engine.predict(img, crop_id="arbitrary_unsupported_species_xyz")
    assert res["success"] is False
    assert res["status"] in ("crop_unconfirmed", "unsupported_crop")
    assert res["quota_deducted"] is False


# =============================================================================
# TEST CASE 13: Coffee leaf with Potato selection via API
# =============================================================================
def test_case_13_coffee_leaf_with_potato_selection():
    """Potato is not in the canonical 7 priority crops; must return CROP_UNCONFIRMED/UNSUPPORTED_CROP."""
    img = get_sample_leaf()
    res = engine.predict(img, crop_id="potato")
    assert res["success"] is False
    assert res["status"] in ("crop_unconfirmed", "unsupported_crop")
    assert res["quota_deducted"] is False


# =============================================================================
# TEST CASE 14: Ambiguous Pepper vs Unambiguous Black Pepper / Bell Pepper
# =============================================================================
def test_case_14_ambiguous_pepper_vs_unambiguous_crops():
    """'pepper' is ambiguous in English and must NOT arbitrarily resolve; 'black pepper' and 'hồ tiêu' resolve safely."""
    # 1. Ambiguous alias 'pepper' must return None (triggering CROP_UNCONFIRMED)
    canon_ambiguous = resolve_canonical_crop("pepper")
    assert canon_ambiguous is None

    # 2. Unambiguous Black Pepper
    canon_black = resolve_canonical_crop("black pepper")
    assert canon_black is not None
    assert canon_black["crop_id"] == "black_pepper"
    assert canon_black["model_dir"] == "Black_Pepper"
    assert canon_black["scientific_name"] == "Piper nigrum"

    canon_tieu = resolve_canonical_crop("hồ tiêu")
    assert canon_tieu is not None
    assert canon_tieu["crop_id"] == "black_pepper"

    # 3. Unambiguous Bell Pepper
    canon_bell = resolve_canonical_crop("bell pepper")
    assert canon_bell is not None
    assert canon_bell["crop_id"] == "bell_pepper"
    assert canon_bell["scientific_name"] == "Capsicum annuum var. grossum"

    # 4. Engine invocation with 'black_pepper' must load Black_Pepper
    img = get_sample_leaf()
    res = engine.predict(img, crop_id="black_pepper")
    assert res["crop_id"] == "black_pepper"
    assert "Black_Pepper" in res["model_id"]


# =============================================================================
# TEST CASE 15: API endpoints enforce Crop Scope Gate without bypass
# =============================================================================
def test_case_15_api_endpoints_enforce_gate():
    """Verify that both api_v1_diagnose and predict endpoints enforce the Crop Scope Gate."""
    from api_server import app
    client = TestClient(app)

    # 1. Test POST /api/plant/diagnose without crop
    dummy_img_bytes = io.BytesIO()
    get_sample_leaf().save(dummy_img_bytes, format="JPEG")
    dummy_img_bytes.seek(0)

    resp = client.post(
        "/api/plant/diagnose",
        files={"image": ("sample.jpg", dummy_img_bytes.getvalue(), "image/jpeg")}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is False
    assert data["status"] == "crop_unconfirmed"
    assert data["quota_deducted"] is False

    # 2. Test POST /api/plant/diagnose with durian
    dummy_img_bytes.seek(0)
    resp_durian = client.post(
        "/api/plant/diagnose",
        files={"image": ("sample.jpg", dummy_img_bytes.getvalue(), "image/jpeg")},
        data={"crop": "durian"}
    )
    assert resp_durian.status_code == 200
    data_durian = resp_durian.json()
    assert data_durian["success"] is False
    assert data_durian["status"] == "unsupported_crop"
    assert data_durian["quota_deducted"] is False

    # 3. Test GET /api/plant/supported-crops
    resp_crops = client.get("/api/plant/supported-crops")
    assert resp_crops.status_code == 200
    crops_data = resp_crops.json()
    assert crops_data["success"] is True
    crop_ids = [c["crop_id"] for c in crops_data["crops"]]
    assert "coffee" in crop_ids
    assert "black_pepper" in crop_ids
    assert "rice" in crop_ids
    assert "durian" in crop_ids
    assert "tomato" in crop_ids
    assert "maize" in crop_ids


# =============================================================================
# TEST CASE 16: OOD Rejection on Bell Pepper Branch (Potato image rejected)
# =============================================================================
def test_case_16_bell_pepper_ood_rejection():
    """When a Potato leaf is submitted with crop='bell_pepper', it must be REJECTED as OOD (CROP_MISMATCH_SUSPECTED) with 0 quota."""
    potato_path = WORKSPACE_DIR / "test_fixtures_colab" / "potato_late_blight.jpg"
    if potato_path.exists():
        img = Image.open(potato_path)
    else:
        img = Image.new("RGB", (256, 256), color=(40, 150, 40))

    res = engine.predict(img, crop_id="bell_pepper")
    assert res["success"] is False
    assert res["status"] == "crop_mismatch_suspected"
    assert res["validation_state"] == STATE_CROP_MISMATCH_SUSPECTED
    assert res["quota_deducted"] is False
    assert "không phải là lá ớt chuông" in res["message"]


# =============================================================================
# TEST CASE 17: Genuine Bell Pepper Leaf Passes with High Confidence
# =============================================================================
def test_case_17_genuine_bell_pepper_leaf_passes():
    """A genuine bell pepper image must pass OOD verification and return DIAGNOSIS_AVAILABLE."""
    pepper_path = WORKSPACE_DIR / "test_fixtures_colab" / "pepper_bacterial_spot.jpg"
    if pepper_path.exists():
        img = Image.open(pepper_path)
        res = engine.predict(img, crop_id="bell_pepper")
        assert res["success"] is True
        assert res["validation_state"] == STATE_DIAGNOSIS_AVAILABLE
        assert res["quota_deducted"] is True
        assert "Bacterial_spot" in res["disease_id"]
        assert res["confidence"] > 0.80


# =============================================================================
# TEST CASE 18: Ambiguous 'pepper' input returns CROP_UNCONFIRMED
# =============================================================================
def test_case_18_ambiguous_pepper_input_rejected():
    """Submitting 'pepper' alone must halt with CROP_UNCONFIRMED and 0 quota deducted."""
    img = get_sample_leaf()
    res = engine.predict(img, crop_id="pepper")
    assert res["success"] is False
    assert res["status"] == "crop_unconfirmed"
    assert res["validation_state"] == STATE_CROP_UNCONFIRMED
    assert res["quota_deducted"] is False


# =============================================================================
# TEST CASE 19: Unambiguous aliases ('sweet pepper', 'hot pepper', 'black pepper')
# =============================================================================
def test_case_19_unambiguous_aliases():
    """Specific English aliases must route to correct canonical crops."""
    assert resolve_canonical_crop("sweet pepper")["crop_id"] == "bell_pepper"
    assert resolve_canonical_crop("sweet_pepper")["crop_id"] == "bell_pepper"
    assert resolve_canonical_crop("hot pepper")["crop_id"] == "chili"
    assert resolve_canonical_crop("hot_pepper")["crop_id"] == "chili"
    assert resolve_canonical_crop("black pepper")["crop_id"] == "black_pepper"


# =============================================================================
# TEST CASE 20: Database Quota Integrity (No turn leakage on rejection)
# =============================================================================
def test_case_20_database_quota_integrity():
    """Verify that failed validation or scope stop never increments used_count in SQLite user_quotas."""
    import gari_quota
    test_client_id = "test_audit_client_integrity_999"

    # Reset quota in database
    gari_quota.reset_quota_for_test(test_client_id, custom_used=0)
    initial_status = gari_quota.get_quota_status(test_client_id)
    assert initial_status["used_count"] == 0

    # Simulate non-leaf submission via engine
    dummy_img = Image.new("RGB", (224, 224), color=(10, 10, 200)) # blue solid
    res = engine.predict(dummy_img, crop_id="coffee")
    assert res["quota_deducted"] is False

    # Check database: used_count must still be 0!
    after_status = gari_quota.get_quota_status(test_client_id)
    assert after_status["used_count"] == 0


# =============================================================================
# TEST CASE 21: Cross-Crop CT-01 (Coffee Leaf into Tomato Model)
# =============================================================================
def test_case_21_cross_crop_coffee_to_tomato():
    """Uploading a Coffee leaf and declaring Tomato must be rejected as CROP_MISMATCH_SUSPECTED with 0 quota."""
    coffee_img_path = WORKSPACE_DIR / "data" / "field_dataset" / "images" / "field_1793374087037_1a78f2_coffee.jpg"
    if coffee_img_path.exists():
        img = Image.open(coffee_img_path)
    else:
        img = get_sample_leaf()
    res = engine.predict(img, crop_id="tomato")
    assert res["success"] is False
    assert res["status"] in ("crop_mismatch_suspected", "crop_mismatch_unverified")
    assert res["validation_state"] in (STATE_CROP_MISMATCH_SUSPECTED, STATE_CROP_MISMATCH_UNVERIFIED)
    assert res["quota_deducted"] is False
    assert "nghi vấn" in res["prediction"].lower() or "không phải" in res["message"].lower()


# =============================================================================
# TEST CASE 22: Cross-Crop CT-04 (Tomato Leaf into Black Pepper Model)
# =============================================================================
def test_case_22_cross_crop_tomato_to_black_pepper():
    """Uploading a Tomato leaf and declaring Black Pepper must be rejected with 0 quota."""
    tomato_img_path = WORKSPACE_DIR / "test_fixtures_colab" / "tomato_early_blight.jpg"
    if tomato_img_path.exists():
        img = Image.open(tomato_img_path)
    else:
        img = get_sample_leaf()
    res = engine.predict(img, crop_id="black_pepper")
    assert res["success"] is False
    assert res["status"] in ("crop_mismatch_suspected", "crop_mismatch_unverified")
    assert res["validation_state"] in (STATE_CROP_MISMATCH_SUSPECTED, STATE_CROP_MISMATCH_UNVERIFIED)
    assert res["quota_deducted"] is False


# =============================================================================
# TEST CASE 23: Cross-Crop CT-03 (Potato Leaf into Coffee Model)
# =============================================================================
def test_case_23_cross_crop_potato_to_coffee():
    """Uploading a Potato leaf and declaring Coffee must be safely rejected with 0 quota."""
    potato_img_path = WORKSPACE_DIR / "test_fixtures_colab" / "potato_late_blight.jpg"
    if potato_img_path.exists():
        img = Image.open(potato_img_path)
    else:
        img = get_sample_leaf()
    res = engine.predict(img, crop_id="coffee")
    assert res["success"] is False
    assert res["status"] in ("crop_mismatch_unverified", "crop_mismatch_suspected")
    assert res["validation_state"] in (STATE_CROP_MISMATCH_UNVERIFIED, STATE_CROP_MISMATCH_SUSPECTED)
    assert res["quota_deducted"] is False


# =============================================================================
# TEST CASE 24: Cross-Crop CT-02 (Rice Leaf into Maize Model)
# =============================================================================
def test_case_24_cross_crop_rice_to_maize():
    """Uploading a Rice leaf and declaring Maize must be rejected with 0 quota."""
    rice_img_path = WORKSPACE_DIR / "test_lua_xoac_la_virus.jpg"
    if rice_img_path.exists():
        img = Image.open(rice_img_path)
    else:
        img = Image.new("RGB", (100, 350), color=(34, 139, 34))
    res = engine.predict(img, crop_id="maize")
    assert res["success"] is False
    assert res["status"] in ("crop_mismatch_suspected", "crop_mismatch_unverified", "image_quality_low")
    assert res["validation_state"] in (STATE_CROP_MISMATCH_SUSPECTED, STATE_CROP_MISMATCH_UNVERIFIED, STATE_IMAGE_QUALITY_LOW)
    assert res["quota_deducted"] is False


# =============================================================================
# TEST CASE 25: Multi-Species / Cluttered Leaf Image
# =============================================================================
def test_case_25_multi_species_or_cluttered():
    """A cluttered multi-species or optical noise image must be halted with 0 quota."""
    arr = np.random.randint(0, 255, (224, 224, 3), dtype=np.uint8)
    clutter_img = Image.fromarray(arr)
    res = engine.predict(clutter_img, crop_id="coffee")
    assert res["success"] is False
    assert res["quota_deducted"] is False
    assert res["validation_state"] in (STATE_NOT_A_LEAF, STATE_IMAGE_QUALITY_LOW, STATE_CROP_MISMATCH_UNVERIFIED)


# =============================================================================
# TEST CASE 26: Concurrent / Replay Protection under Rejected Cross-Crop
# =============================================================================
def test_case_26_concurrent_replay_cross_crop():
    """Replaying a rejected cross-crop request must return cached rejection without deducting quota."""
    from api_server import app
    client = TestClient(app)

    coffee_img_path = WORKSPACE_DIR / "data" / "field_dataset" / "images" / "field_1793374087037_1a78f2_coffee.jpg"
    if coffee_img_path.exists():
        img_bytes = coffee_img_path.read_bytes()
    else:
        buf = io.BytesIO()
        get_sample_leaf().save(buf, format="JPEG")
        img_bytes = buf.getvalue()

    headers = {
        "X-Client-Identifier": "guest_replay_test_user",
        "X-Idempotency-Key": "idem_cross_crop_replay_test_1"
    }

    # First attempt: rejected
    resp1 = client.post(
        "/api/plant/diagnose",
        data={"crop": "tomato"},
        files={"image": ("test.jpg", img_bytes, "image/jpeg")},
        headers=headers
    )
    assert resp1.status_code == 200
    data1 = resp1.json()
    assert data1["success"] is False
    assert data1["quota_deducted"] is False

    # Second attempt: replayed from cache, still 0 quota deducted
    resp2 = client.post(
        "/api/plant/diagnose",
        data={"crop": "tomato"},
        files={"image": ("test.jpg", img_bytes, "image/jpeg")},
        headers=headers
    )
    assert resp2.status_code == 200
    data2 = resp2.json()
    assert data2["success"] is False
    assert data2["quota_deducted"] is False
    assert data2.get("idempotent_replay") is True or resp2.headers.get("X-Idempotency-Status") == "HIT"


# =============================================================================
# TEST CASE 27: IMG-01 Reproduction — Coffee Leaf with Potato Top-1 on Model tong
# =============================================================================
def test_case_27_img01_coffee_alien_reproduction():
    """Real Model Test: Genuine field coffee leaf with Model tong Potato top-1 must NOT be accepted as confirmed."""
    coffee_img_path = WORKSPACE_DIR / "data" / "field_dataset" / "images" / "field_1793374087037_1a78f2_coffee.jpg"
    if not coffee_img_path.exists():
        return
    img = Image.open(coffee_img_path)
    res = engine.predict(img, crop_id="coffee")
    assert res["success"] is False
    assert res["validation_state"] in (STATE_CROP_MISMATCH_SUSPECTED, STATE_CROP_MISMATCH_UNVERIFIED)
    assert res["quota_deducted"] is False
    assert res["disease_id"] is None
    assert len(res.get("recommendations", [])) == 0


# =============================================================================
# TEST CASE 28: Pepper Fixture Ground Truth Disambiguation
# =============================================================================
def test_case_28_pepper_ground_truth_disambiguation():
    """Real Model Test: pepper_healthy (Capsicum annuum) declared as black_pepper (Piper nigrum) must be rejected."""
    pepper_img_path = WORKSPACE_DIR / "test_fixtures_colab" / "pepper_healthy.jpg"
    if not pepper_img_path.exists():
        return
    img = Image.open(pepper_img_path)
    # Passed into black_pepper (Piper nigrum): must be rejected
    res_black = engine.predict(img, crop_id="black_pepper")
    assert res_black["success"] is False
    assert res_black["validation_state"] in (STATE_CROP_MISMATCH_SUSPECTED, STATE_CROP_MISMATCH_UNVERIFIED)
    assert res_black["quota_deducted"] is False

    # Passed into bell_pepper (Capsicum annuum): matches species
    res_bell = engine.predict(img, crop_id="bell_pepper")
    assert res_bell["success"] is True
    assert res_bell["validation_state"] == STATE_DIAGNOSIS_AVAILABLE
    assert res_bell["is_verified"] is True
    assert res_bell["quota_deducted"] is True


# =============================================================================
# TEST CASE 29: Rice Morphology — Square Canvas vs Landscape Canvas
# =============================================================================
def test_case_29_rice_morphology_square_vs_landscape():
    """Morphology Integration Test: Rice leaf in square canvas (512x512) must NOT be rejected as shape mismatch."""
    from gari_crop_registry import HeuristicCropVerifier
    verifier = HeuristicCropVerifier()
    
    # 512x512 square frame
    sq_img = Image.new("RGB", (512, 512), color=(255, 255, 255))
    for y in range(40, 480):
        for x in range(240, 270):
            sq_img.putpixel((x, y), (34, 139, 34))
            
    res_sq = verifier.verify_crop_match(sq_img, "rice")
    assert res_sq["is_match"] is not False # Must not be falsely rejected!
    assert res_sq["verification_status"] == STATE_CROP_MISMATCH_UNVERIFIED

    # 800x400 landscape frame
    land_img = sq_img.resize((800, 400))
    res_land = verifier.verify_crop_match(land_img, "rice")
    assert res_land["is_match"] is not False
    assert res_land["verification_status"] == STATE_CROP_MISMATCH_UNVERIFIED


# =============================================================================
# TEST CASE 30: Rice Morphology — Rotated Images
# =============================================================================
def test_case_30_rice_morphology_rotation():
    """Morphology Integration Test: Rotated rice leaf (45 and 90 deg) must not be falsely rejected."""
    from gari_crop_registry import HeuristicCropVerifier
    verifier = HeuristicCropVerifier()
    test_leaf_path = WORKSPACE_DIR / "test_fixtures_colab" / "test_leaf.jpg"
    if not test_leaf_path.exists():
        return
    im = Image.open(test_leaf_path)
    for deg in [45, 90]:
        im_rot = im.rotate(deg, expand=True)
        res_rot = verifier.verify_crop_match(im_rot, "rice")
        assert res_rot["is_match"] is not False
        assert res_rot["verification_status"] == STATE_CROP_MISMATCH_UNVERIFIED


# =============================================================================
# TEST CASE 31: Global Invariant — is_verified=false Never Coexists with DIAGNOSIS_AVAILABLE
# =============================================================================
def test_case_31_is_verified_false_contract():
    """API Invariant Test: When is_verified is False, validation_state MUST NOT be DIAGNOSIS_AVAILABLE."""
    # Test across multiple crops
    coffee_img_path = WORKSPACE_DIR / "data" / "field_dataset" / "images" / "field_1793374087037_1a78f2_coffee.jpg"
    if coffee_img_path.exists():
        img = Image.open(coffee_img_path)
        res = engine.predict(img, crop_id="coffee")
        if res.get("is_verified") is False:
            assert res["validation_state"] != STATE_DIAGNOSIS_AVAILABLE
            assert res["success"] is False
            assert res["quota_deducted"] is False
            assert res["disease_id"] is None


# =============================================================================
# TEST CASE 32: Unverified States Never Expose Recommendations
# =============================================================================
def test_case_32_no_recommendations_on_unverified():
    """API Invariant Test: Unverified results must have empty/suppressed recommendations."""
    img = get_sample_leaf()
    res = engine.predict(img, crop_id="coffee")
    if not res.get("is_verified", False):
        assert len(res.get("recommendations", [])) == 0
        assert len(res.get("symptoms", [])) == 0
        assert len(res.get("causes", [])) == 0


# =============================================================================
# TEST CASE 33: Zero Quota Deduction on Unverified States across Endpoints
# =============================================================================
def test_case_33_zero_quota_on_unverified_endpoints():
    """Integration Test: Calling endpoints with unverified crop must not deduct quota."""
    from api_server import app
    client = TestClient(app)
    buf = io.BytesIO()
    get_sample_leaf().save(buf, format="JPEG")
    img_bytes = buf.getvalue()

    for endpoint in ["/api/plant/diagnose", "/api/predict"]:
        resp = client.post(
            endpoint,
            data={"crop": "coffee"},
            files={"image": ("test.jpg", img_bytes, "image/jpeg")},
            headers={"X-Client-Identifier": f"guest_unverified_{endpoint.replace('/', '_')}"}
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["quota_deducted"] is False
        assert data["success"] is False


# =============================================================================
# TEST CASE 34: State Semantics Uniformity Across Public Diagnosis Endpoints
# =============================================================================
def test_case_34_all_diagnosis_endpoints_contract():
    """Integration Test: Public diagnosis endpoints must return identical validation_state for unverified crops."""
    from api_server import app
    client = TestClient(app)
    buf = io.BytesIO()
    get_sample_leaf().save(buf, format="JPEG")
    img_bytes = buf.getvalue()

    states = []
    endpoints = ["/api/plant/diagnose", "/api/predict", "/predict"]
    for ep in endpoints:
        resp = client.post(
            ep,
            data={"crop": "coffee"},
            files={"image": ("test.jpg", img_bytes, "image/jpeg")},
            headers={"X-Client-Identifier": "guest_endpoint_sync_test"}
        )
        assert resp.status_code == 200
        data = resp.json()
        states.append(data.get("validation_state"))

    # All endpoints must yield identical state
    assert len(set(states)) == 1, f"Endpoints returned inconsistent states: {states}"
    assert states[0] in (STATE_CROP_MISMATCH_UNVERIFIED, STATE_CROP_MISMATCH_SUSPECTED)


# =============================================================================
# TEST CASE 35: Frontend Rendering Contract for Unverified States
# =============================================================================
def test_case_35_frontend_unverified_rendering_contract():
    """Mock/Frontend Contract Test: Frontend predict.html must halt on CROP_MISMATCH_UNVERIFIED without activeResultCard."""
    predict_html_path = WORKSPACE_DIR / "frontend2" / "predict.html"
    assert predict_html_path.exists()
    content = predict_html_path.read_text(encoding="utf-8")
    
    # Must contain branching for CROP_MISMATCH_UNVERIFIED that stops pipeline and renders notice
    assert "CROP_MISMATCH_UNVERIFIED" in content
    assert "setDiagnosisState('unverified'" in content
    assert "renderPipelineResponse" in content


