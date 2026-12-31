"""
GARI AI LAB — Canonical Crop Registry & Diagnostic Scope Gateway
Authoritative crop taxonomy, species boundaries, and safety verification.
Enforces strict separation between botanical crops and disease models.
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from PIL import Image
import numpy as np

logger = logging.getLogger("gari_registry")

# =============================================================================
# MANDATORY 9 DIAGNOSTIC LIFECYCLE STATES
# =============================================================================
STATE_NOT_A_LEAF = "NOT_A_LEAF"
STATE_IMAGE_QUALITY_LOW = "IMAGE_QUALITY_LOW"
STATE_CROP_UNCONFIRMED = "CROP_UNCONFIRMED"
STATE_UNSUPPORTED_CROP = "UNSUPPORTED_CROP"
STATE_MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
STATE_CROP_MISMATCH_SUSPECTED = "CROP_MISMATCH_SUSPECTED"
STATE_CROP_MISMATCH_UNVERIFIED = "CROP_MISMATCH_UNVERIFIED"
STATE_DIAGNOSIS_UNCERTAIN = "DIAGNOSIS_UNCERTAIN"
STATE_DIAGNOSIS_AVAILABLE = "DIAGNOSIS_AVAILABLE"

ALL_DIAGNOSTIC_STATES = (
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

# =============================================================================
# STEP 1: CANONICAL CROP REGISTRY (7+ PRIORITY CROPS)
# =============================================================================
# Crop ID -> Canonical Metadata
CANONICAL_CROPS: Dict[str, Dict[str, Any]] = {
    "coffee": {
        "id": "coffee",
        "crop_id": "coffee",
        "name_vi": "Cà phê",
        "name_en": "Coffee",
        "scientific_name": "Coffea canephora / Coffea arabica",
        "family": "Rubiaceae",
        "supported_model": "Coffee",
        "disease_model_dir": "Coffee",
        "model_dir": "Coffee",
        "arch": "convnext_small",
        "has_disease_model": True,
        "supported_classes": [
            "Berry_blotch",
            "Cercospora_brown_eye_spot",
            "Healthy",
            "Leaf_miner",
            "Phoma",
            "Red_spider_mite",
            "Rust"
        ],
        "validation_status": "VERIFIED",
        "unsupported_reason": None,
        "aliases": [
            "coffee", "cà phê", "ca phe", "cà_phê", "ca_phe",
            "coffea", "coffea canephora", "coffea arabica"
        ]
    },
    "black_pepper": {
        "id": "black_pepper",
        "crop_id": "black_pepper",
        "name_vi": "Hồ tiêu",
        "name_en": "Black Pepper",
        "scientific_name": "Piper nigrum",
        "family": "Piperaceae",
        "supported_model": "Black_Pepper",
        "disease_model_dir": "Black_Pepper",
        "model_dir": "Black_Pepper",
        "arch": "convnext_small",
        "has_disease_model": True,
        "supported_classes": [
            "Healthy",
            "leaf_blight",
            "yellow_mottle_virus"
        ],
        "validation_status": "VERIFIED",
        "unsupported_reason": None,
        "aliases": [
            "black_pepper", "black pepper", "hồ tiêu", "ho tieu", "tiêu", "tieu",
            "hồ_tiêu", "ho_tieu", "piper nigrum", "tiêu đen", "tieu den"
        ]
    },
    "rice": {
        "id": "rice",
        "crop_id": "rice",
        "name_vi": "Lúa",
        "name_en": "Rice",
        "scientific_name": "Oryza sativa",
        "family": "Poaceae",
        "supported_model": "Rice",
        "disease_model_dir": "Rice",
        "model_dir": "Rice",
        "arch": "convnext_small",
        "has_disease_model": True,
        "supported_classes": [
            "Bacterial_blight",
            "Bacterial_leaf_streak",
            "Bacterial_panicle_blight",
            "Blast",
            "Brown_spot",
            "Dead_heart",
            "Downy_mildew",
            "Healthy",
            "Hispa",
            "Leaf_scald",
            "Narrow_brown_leaf_spot",
            "Neck_blast",
            "Sheath_blight",
            "Tungro"
        ],
        "validation_status": "VERIFIED",
        "unsupported_reason": None,
        "aliases": [
            "rice", "lúa", "lua", "lúa_nước", "lua_nuoc",
            "oryza sativa", "lúa nước"
        ]
    },
    "durian": {
        "id": "durian",
        "crop_id": "durian",
        "name_vi": "Sầu riêng",
        "name_en": "Durian",
        "scientific_name": "Durio zibethinus",
        "family": "Malvaceae",
        "supported_model": None,
        "disease_model_dir": None,
        "model_dir": None,
        "arch": None,
        "has_disease_model": False,
        "supported_classes": [],
        "validation_status": "UNSUPPORTED",
        "unsupported_reason": "Cây sầu riêng hiện chưa có mô hình chẩn đoán bệnh cục bộ trên hệ thống Gari. Gari hiện chỉ hỗ trợ ghi nhật ký và theo dõi sinh trưởng.",
        "aliases": [
            "durian", "sầu riêng", "sau rieng", "sầu_riêng", "sau_rieng",
            "durio zibethinus", "ri6", "monthong", "dona"
        ]
    },
    "tomato": {
        "id": "tomato",
        "crop_id": "tomato",
        "name_vi": "Cà chua",
        "name_en": "Tomato",
        "scientific_name": "Solanum lycopersicum",
        "family": "Solanaceae",
        "supported_model": "Tomato",
        "disease_model_dir": "Tomato",
        "model_dir": "Tomato",
        "arch": "convnext_small",
        "has_disease_model": True,
        "supported_classes": [
            "Bacterial_spot",
            "Early_blight",
            "Fusarium_wilt",
            "Healthy",
            "Late_blight",
            "Leaf_miner",
            "Leaf_mold",
            "Mosaic_virus",
            "Septoria_leaf_spot",
            "Spider_mites",
            "Target_spot",
            "Verticillium_wilt",
            "Yellow_leaf_curl_virus"
        ],
        "validation_status": "VERIFIED",
        "unsupported_reason": None,
        "aliases": [
            "tomato", "cà chua", "ca chua", "cà_chua", "ca_chua",
            "solanum lycopersicum"
        ]
    },
    "bell_pepper": {
        "id": "bell_pepper",
        "crop_id": "bell_pepper",
        "name_vi": "Ớt chuông",
        "name_en": "Bell Pepper",
        "scientific_name": "Capsicum annuum var. grossum",
        "family": "Solanaceae",
        "supported_model": "Model tong",
        "disease_model_dir": "Model tong",
        "model_dir": "Model tong",
        "arch": "vit_base",
        "has_disease_model": True,
        "supported_classes": [
            "Pepper,_bell___Bacterial_spot",
            "Pepper,_bell___healthy"
        ],
        "validation_status": "VERIFIED",
        "unsupported_reason": None,
        "aliases": [
            "bell_pepper", "bell pepper", "sweet_pepper", "sweet pepper", "ớt chuông", "ot chuong",
            "ớt ngọt", "ot ngot", "pepper_bell", "capsicum annuum var. grossum"
        ]
    },
    "chili": {
        "id": "chili",
        "crop_id": "chili",
        "name_vi": "Ớt cay",
        "name_en": "Chili",
        "scientific_name": "Capsicum frutescens / Capsicum annuum",
        "family": "Solanaceae",
        "supported_model": None,
        "disease_model_dir": None,
        "model_dir": None,
        "arch": None,
        "has_disease_model": False,
        "supported_classes": [],
        "validation_status": "UNSUPPORTED",
        "unsupported_reason": "Ớt cay / ớt chỉ thiên hiện chưa có mô hình chẩn đoán bệnh cục bộ (thán thư, héo xanh vi khuẩn). Mô hình ớt chuông hiện tại không tương thích để chẩn đoán cho ớt cay.",
        "aliases": [
            "chili", "chilli", "hot pepper", "hot_pepper", "chili pepper", "chili_pepper",
            "ớt cay", "ot cay", "ớt chỉ thiên", "ot chi thien", "ớt hiểm", "ot hiem", "ớt", "ot"
        ]
    },
    "maize": {
        "id": "maize",
        "crop_id": "maize",
        "name_vi": "Ngô",
        "name_en": "Maize",
        "scientific_name": "Zea mays",
        "family": "Poaceae",
        "supported_model": "Maize",
        "disease_model_dir": "Maize",
        "model_dir": "Maize",
        "arch": "convnext_small",
        "has_disease_model": True,
        "supported_classes": [
            "Common_rust",
            "Fall_armyworm",
            "Grasshopper_damage",
            "Gray_leaf_spot",
            "Healthy",
            "Holcus_leaf_spot",
            "Leaf_beetle",
            "Maize_lethal_necrosis",
            "Maize_streak_virus",
            "Northern_leaf_blight",
            "Smut"
        ],
        "validation_status": "VERIFIED",
        "unsupported_reason": None,
        "aliases": [
            "maize", "corn", "ngô", "ngo", "bắp", "bap", "zea mays"
        ]
    }
}

# =============================================================================
# GENERAL CROP CATALOG (COMPATIBILITY & EXTENDED METADATA)
# =============================================================================
CROP_CATALOG: Dict[str, Dict[str, Any]] = {
    "Apple": {"vi_name": "Táo tây", "en_name": "Apple", "folder": "Apple", "has_disease_model": True, "detector": "both"},
    "Apricot": {"vi_name": "Mơ tây", "en_name": "Apricot", "folder": "Apricot", "has_disease_model": True, "detector": "new"},
    "Banana": {"vi_name": "Chuối", "en_name": "Banana", "folder": "Banana", "has_disease_model": True, "detector": "original"},
    "Betel": {"vi_name": "Trầu không", "en_name": "Betel", "folder": "Betel", "has_disease_model": True, "detector": "new"},
    "Bitter_gourd": {"vi_name": "Mướp đắng (Khổ qua)", "en_name": "Bitter Gourd", "folder": "Bitter_gourd", "has_disease_model": True, "detector": "new"},
    "Black_Pepper": {"vi_name": "Hồ tiêu", "en_name": "Black Pepper", "folder": "Black_Pepper", "has_disease_model": True, "detector": "new"},
    "Bottle_gourd": {"vi_name": "Bầu sao (Bầu nậm)", "en_name": "Bottle Gourd", "folder": "Bottle_gourd", "has_disease_model": True, "detector": "new"},
    "Brinjal": {"vi_name": "Cà tím", "en_name": "Brinjal (Eggplant)", "folder": "Brinjal", "has_disease_model": True, "detector": "original"},
    "Cashew": {"vi_name": "Điều (Đào lộn hột)", "en_name": "Cashew", "folder": "Cashew", "has_disease_model": True, "detector": "both"},
    "Cassava": {"vi_name": "Sắn (Khoai mì)", "en_name": "Cassava", "folder": "Cassava", "has_disease_model": True, "detector": "new"},
    "Cherry": {"vi_name": "Anh đào (Cherry)", "en_name": "Cherry", "folder": "Cherry", "has_disease_model": True, "detector": "both"},
    "Chrysanthemum": {"vi_name": "Hoa cúc", "en_name": "Chrysanthemum", "folder": "Chrysanthemum", "has_disease_model": True, "detector": "new"},
    "Citrus": {"vi_name": "Cây có múi (Cam, Chanh, Bưởi)", "en_name": "Citrus", "folder": "Citrus", "has_disease_model": True, "detector": "new"},
    "Coconut": {"vi_name": "Dừa", "en_name": "Coconut", "folder": "Coconut", "has_disease_model": True, "detector": "original"},
    "Coffee": {"vi_name": "Cà phê", "en_name": "Coffee", "folder": "Coffee", "has_disease_model": True, "detector": "new"},
    "Cucumber": {"vi_name": "Dưa chuột (Dưa leo)", "en_name": "Cucumber", "folder": "Cucumber", "has_disease_model": True, "detector": "new"},
    "Cucurbit": {"vi_name": "Họ bầu bí (Bí ngô, dưa bở)", "en_name": "Cucurbit", "folder": "Cucurbit", "has_disease_model": True, "detector": "new"},
    "Custard_apple": {"vi_name": "Mãng cầu ta (Na)", "en_name": "Custard Apple", "folder": "Custard_apple", "has_disease_model": True, "detector": "original"},
    "Fig": {"vi_name": "Quả sung (Vả tây)", "en_name": "Fig", "folder": "Fig", "has_disease_model": True, "detector": "new"},
    "Grape": {"vi_name": "Nho", "en_name": "Grape", "folder": "Grape", "has_disease_model": True, "detector": "new"},
    "Guava": {"vi_name": "Ổi", "en_name": "Guava", "folder": "Guava", "has_disease_model": True, "detector": "original"},
    "Loquat": {"vi_name": "Sơn tra (Tỳ bà)", "en_name": "Loquat", "folder": "Loquat", "has_disease_model": True, "detector": "new"},
    "Maize": {"vi_name": "Ngô (Bắp)", "en_name": "Maize (Corn)", "folder": "Maize", "has_disease_model": True, "detector": "new"},
    "Mango": {"vi_name": "Xoài", "en_name": "Mango", "folder": "Mango", "has_disease_model": True, "detector": "both"},
    "Mulberry": {"vi_name": "Dâu tằm", "en_name": "Mulberry", "folder": "Mulberry", "has_disease_model": True, "detector": "original"},
    "okra": {"vi_name": "Đậu bắp", "en_name": "Okra", "folder": "okra", "has_disease_model": True, "detector": "original"},
    "Papaya": {"vi_name": "Đu đủ", "en_name": "Papaya", "folder": "Papaya", "has_disease_model": True, "detector": "original"},
    "Peach": {"vi_name": "Đào", "en_name": "Peach", "folder": "Peach", "has_disease_model": True, "detector": "new"},
    "Pear": {"vi_name": "Lê", "en_name": "Pear", "folder": "Pear", "has_disease_model": True, "detector": "new"},
    "pomrgranet": {"vi_name": "Lựu", "en_name": "Pomegranate", "folder": "pomrgranet", "has_disease_model": True, "detector": "original"},
    "Potato": {"vi_name": "Khoai tây", "en_name": "Potato", "folder": "Potato", "has_disease_model": True, "detector": "new"},
    "Rice": {"vi_name": "Lúa nước", "en_name": "Rice", "folder": "Rice", "has_disease_model": True, "detector": "new"},
    "Ridge_gourd": {"vi_name": "Mướp khía", "en_name": "Ridge Gourd", "folder": "Ridge_gourd", "has_disease_model": True, "detector": "new"},
    "Rose": {"vi_name": "Hoa hồng", "en_name": "Rose", "folder": "Rose", "has_disease_model": True, "detector": "both"},
    "Snake_gourd": {"vi_name": "Mướp rắn", "en_name": "Snake Gourd", "folder": "Snake_gourd", "has_disease_model": True, "detector": "new"},
    "Soybean": {"vi_name": "Đậu nành (Đậu tương)", "en_name": "Soybean", "folder": "Soybean", "has_disease_model": True, "detector": "new"},
    "Strawberry": {"vi_name": "Dâu tây", "en_name": "Strawberry", "folder": "Strawberry", "has_disease_model": True, "detector": "both"},
    "Sugarcane": {"vi_name": "Mía", "en_name": "Sugarcane", "folder": "Sugarcane", "has_disease_model": True, "detector": "new"},
    "Tea": {"vi_name": "Chè (Trà)", "en_name": "Tea", "folder": "Tea", "has_disease_model": True, "detector": "new"},
    "Tomato": {"vi_name": "Cà chua", "en_name": "Tomato", "folder": "Tomato", "has_disease_model": True, "detector": "new"},
    "Walnut": {"vi_name": "Óc chó", "en_name": "Walnut", "folder": "Walnut", "has_disease_model": True, "detector": "new"},
    "Watermelon": {"vi_name": "Dưa hấu", "en_name": "Watermelon", "folder": "Watermelon", "has_disease_model": True, "detector": "original"},
    "Pepper": {"vi_name": "Ớt ngọt (Ớt chuông)", "en_name": "Pepper", "folder": "Model tong", "has_disease_model": True, "detector": "new", "model_type": "vit", "classes": ["Pepper__bell___Bacterial_spot", "Pepper__bell___healthy"]},
    "Raspberry": {"vi_name": "Mâm xôi", "en_name": "Raspberry", "folder": None, "has_disease_model": False, "detector": "new", "unsupported_reason": "Cây mâm xôi chưa có mô hình chẩn đoán bệnh cục bộ."},
    "Sorghum": {"vi_name": "Lúa miến (Bo bo)", "en_name": "Sorghum", "folder": None, "has_disease_model": False, "detector": "new", "unsupported_reason": "Cây lúa miến chưa có mô hình chẩn đoán bệnh cục bộ."},
    "Squash": {"vi_name": "Bí ngô (Bí đỏ)", "en_name": "Squash", "folder": "Model tong", "has_disease_model": True, "detector": "new", "model_type": "vit", "classes": ["Squash___Powdery_mildew"]},
    "durian": {"vi_name": "Sầu riêng", "en_name": "Durian", "folder": None, "has_disease_model": False, "detector": "new", "unsupported_reason": "Cây sầu riêng chưa có mô hình chẩn đoán bệnh cục bộ."},
}

ALIAS_MAP: Dict[str, str] = {
    "castard_apple": "Custard_apple",
    "custard_apple": "Custard_apple",
    "pomegranate": "pomrgranet",
    "pomrgranet": "pomrgranet",
    "okra": "okra",
    "eggplant": "Brinjal",
    "corn": "Maize",
    "maize": "Maize",
    "black_pepper": "Black_Pepper",
    "bitter_gourd": "Bitter_gourd",
    "bottle_gourd": "Bottle_gourd",
    "ridge_gourd": "Ridge_gourd",
    "snake_gourd": "Snake_gourd",
    "sau_rieng": "durian",
    "sầu_riêng": "durian",
}


# Ambiguous crop aliases that cannot be uniquely resolved to a single canonical crop.
# Submissions with these aliases are rejected with CROP_UNCONFIRMED to prevent misdiagnosis.
AMBIGUOUS_CROP_ALIASES: Dict[str, str] = {
    "pepper": "Từ khóa 'pepper' không đủ rõ ràng. Vui lòng chọn cụ thể: Hồ tiêu (black_pepper), Ớt chuông (bell_pepper), hoặc Ớt cay (chili).",
    "peppers": "Từ khóa 'peppers' không đủ rõ ràng. Vui lòng chọn cụ thể: Hồ tiêu (black_pepper), Ớt chuông (bell_pepper), hoặc Ớt cay (chili).",
    "capsicum": "Từ khóa 'capsicum' bao gồm cả ớt chuông và ớt cay. Vui lòng chỉ định cụ thể 'bell_pepper' hoặc 'chili'."
}


def resolve_canonical_crop(crop_input: Optional[str]) -> Optional[Dict[str, Any]]:
    """
    Authoritative canonical crop resolution.
    Strictly distinguishes:
      - black_pepper (Piper nigrum) vs bell_pepper (Capsicum annuum var. grossum) vs chili (Capsicum frutescens/annuum).
    Rejects ambiguous aliases (such as 'pepper') with None to enforce explicit user selection.
    """
    if not crop_input:
        return None
    raw = str(crop_input).strip().lower()
    if raw in ("auto", "detect", "all", "", "unknown", "none", "null"):
        return None

    # 0. Check ambiguous aliases that require explicit user clarification
    if raw in AMBIGUOUS_CROP_ALIASES:
        logger.warning("[CROP_REGISTRY] Ambiguous crop alias '%s' rejected. Clarification required: %s", raw, AMBIGUOUS_CROP_ALIASES[raw])
        return None

    # 1. Exact match in CANONICAL_CROPS
    if raw in CANONICAL_CROPS:
        return CANONICAL_CROPS[raw]

    # 2. Check canonical aliases & localized names
    for cid, meta in CANONICAL_CROPS.items():
        if raw == cid:
            return meta
        if raw == meta["name_vi"].lower() or raw == meta["name_en"].lower():
            return meta
        if raw == meta["scientific_name"].lower():
            return meta
        if raw in meta.get("aliases", []):
            return meta

    # 3. Clean string match (replace hyphens/spaces with underscores)
    clean = raw.replace("-", "_").replace(" ", "_")
    if clean in AMBIGUOUS_CROP_ALIASES:
        logger.warning("[CROP_REGISTRY] Ambiguous crop alias '%s' rejected.", clean)
        return None
    if clean in CANONICAL_CROPS:
        return CANONICAL_CROPS[clean]
    for cid, meta in CANONICAL_CROPS.items():
        if clean in meta.get("aliases", []):
            return meta

    return None


def normalize_crop_id(crop_input: Optional[str]) -> Optional[str]:
    """Legacy helper for backward compatibility."""
    canonical = resolve_canonical_crop(crop_input)
    if canonical:
        return canonical["crop_id"]

    if not crop_input:
        return None
    raw = str(crop_input).strip()
    if raw.lower() in ("auto", "detect", "all", ""):
        return None

    if raw in CROP_CATALOG:
        return raw

    clean_key = raw.lower().replace("-", "_").replace(" ", "_")
    if clean_key in ALIAS_MAP:
        return ALIAS_MAP[clean_key]

    for cid in CROP_CATALOG:
        if cid.lower() == clean_key:
            return cid

    return raw


def get_crop_metadata(crop_id: str) -> Optional[Dict[str, Any]]:
    canonical = resolve_canonical_crop(crop_id)
    if canonical:
        return canonical
    cid = normalize_crop_id(crop_id)
    if not cid:
        return None
    return CROP_CATALOG.get(cid)


def get_vietnamese_crop_name(crop_id: str) -> str:
    canonical = resolve_canonical_crop(crop_id)
    if canonical:
        return f"{canonical['name_vi']} ({canonical['name_en']})"
    meta = get_crop_metadata(crop_id)
    if meta:
        return f"{meta.get('vi_name', crop_id)} ({meta.get('en_name', crop_id)})"
    return crop_id.replace("_", " ").title()


# =============================================================================
# STEP 6: CROP MISMATCH VERIFICATION INTERFACE
# =============================================================================
class CropVerifierInterface:
    """
    Interface for independent crop verification.
    Prevents trusting user crop input blindly without falling into
    the circular validation trap of closed-set disease models.
    """
    def verify_crop_match(self, img: Image.Image, expected_crop_id: str) -> Dict[str, Any]:
        raise NotImplementedError


class HeuristicCropVerifier(CropVerifierInterface):
    """
    Rule-based botanical morphology verification.
    Evaluates leaf-region geometry rather than full-image canvas dimensions.
    Does NOT use Model tong to avoid circular validation.
    """
    def _extract_leaf_geometry(self, img: Image.Image) -> Dict[str, Any]:
        """
        Attempts to detect leaf region via botanical color thresholding.
        Returns a dict with segmentation status and aspect ratio if reliable.
        """
        try:
            arr = np.asarray(img.convert("RGB"), dtype=np.float32)
            R, G, B = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
            
            # Botanical Excess Green Index (ExG)
            exg = 2.0 * G - R - B
            botanical_mask = ((exg > 10.0) & (G > R * 0.8) & (G > B * 0.9)) | \
                             ((R > 60.0) & (G > 40.0) & (B < R * 0.8) & (np.abs(R - G) < 40.0))
            
            total_pixels = img.width * img.height
            botanical_pixels = int(np.sum(botanical_mask))
            coverage = botanical_pixels / max(total_pixels, 1)
            
            # If leaf covers almost whole image (> 85%), camera is zoomed in on leaf surface;
            # geometry of the blade boundary cannot be observed from full frame.
            if coverage > 0.85:
                return {
                    "is_reliable": False,
                    "reason": "CLOSE_UP_MACRO_FRAME",
                    "coverage": round(coverage, 3),
                    "aspect_ratio": 1.0
                }
            
            # If botanical tissue is too small (< 8%), segmentation is unreliable
            if coverage < 0.08:
                return {
                    "is_reliable": False,
                    "reason": "INSUFFICIENT_BOTANICAL_TISSUE",
                    "coverage": round(coverage, 3),
                    "aspect_ratio": 1.0
                }
            
            y_indices, x_indices = np.where(botanical_mask)
            if len(y_indices) < 50:
                return {"is_reliable": False, "reason": "FEW_PIXELS", "coverage": round(coverage, 3)}
            
            # Second central moments / PCA aspect ratio (orientation-invariant)
            x_centered = x_indices - np.mean(x_indices)
            y_centered = y_indices - np.mean(y_indices)
            cov = np.cov(x_centered, y_centered)
            if cov.shape == (2, 2):
                eigenvalues = np.linalg.eigvals(cov)
                l1, l2 = float(np.max(np.real(eigenvalues))), float(np.min(np.real(eigenvalues)))
                if l2 > 1e-4:
                    pca_aspect_ratio = float(np.sqrt(l1 / l2))
                else:
                    pca_aspect_ratio = 10.0
            else:
                pca_aspect_ratio = 1.0
            
            return {
                "is_reliable": True,
                "coverage": round(coverage, 3),
                "aspect_ratio": round(pca_aspect_ratio, 2)
            }
        except Exception:
            return {"is_reliable": False, "reason": "EXTRACTION_EXCEPTION"}

    def verify_crop_match(self, img: Image.Image, expected_crop_id: str) -> Dict[str, Any]:
        canonical = resolve_canonical_crop(expected_crop_id)
        if not canonical:
            return {
                "is_match": None,
                "verification_status": "CROP_UNCONFIRMED",
                "confidence": 0.0,
                "message": "Không thể kiểm định hình thái: loài cây chưa được xác nhận."
            }

        cid = canonical["crop_id"]
        geom = self._extract_leaf_geometry(img)

        # Botanical morphological rules:
        # Heuristic leaf-region geometry is insufficient to definitively reject agricultural photos
        # because phone cameras, rotation, zooming, and framing distort 2D projected geometry.
        # In accordance with Task 3 safety guidelines: If leaf segmentation is unreliable or lacks
        # evaluated semantic boundaries, the system returns CROP_MISMATCH_UNVERIFIED instead of
        # rejecting genuine leaves based on aspect ratio.
        return {
            "is_match": None,
            "verification_status": "CROP_MISMATCH_UNVERIFIED",
            "confidence": 0.0,
            "ground_truth_status": "UNVERIFIED",
            "message": f"Chưa có bộ phân loại loài thực vật độc lập để xác minh loài '{canonical['name_vi']}' (Ground truth: UNVERIFIED).",
            "reason": "Hệ thống thiếu bộ kiểm định loài thực vật độc lập để chứng thực ảnh chụp đúng loài cây đã chọn.",
            "geometry": geom
        }
