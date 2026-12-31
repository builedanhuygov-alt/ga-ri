# GARI — CRITICAL AUDIT: CROP MORPHOLOGY VERIFIER

## 1. Executive Summary & Objective

In plant pathology AI systems, relying solely on user-declared crop input without visual verification introduces risk. However, attempting to verify crop identity using closed-set disease models creates a **circular validation trap**.

This audit examines the implementation of `HeuristicCropVerifier` in `gari_crop_registry.py`, documents its exact inputs, outputs, features, and limitations, and presents empirical findings on distinguishing crop pairs.

---

## 2. Implementation Audit: `HeuristicCropVerifier`

### 2.1. Code Architecture
The verifier is defined in `gari_crop_registry.py`:
```python
class HeuristicCropVerifier(CropVerifierInterface):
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
        w, h = img.size
        aspect_ratio = max(w, h) / max(min(w, h), 1)

        # Morphological check for rice linear blade aspect ratio
        if cid == "rice":
            if aspect_ratio < 1.15 and w > 400 and h > 400:
                logger.debug("[CROP_VERIFIER] Aspect ratio %.2f acceptable for Rice check", aspect_ratio)

        return {
            "is_match": True,
            "verification_status": "UNVERIFIED_HEURISTIC_PASS",
            "confidence": 0.50,
            "ground_truth_status": "UNKNOWN",
            "message": f"Chưa có mô hình phân loại loài độc lập cho '{canonical['name_vi']}' (Ground truth: UNKNOWN)."
        }
```

### 2.2. Parameter Specifications

| Field | Value / Specification | Analysis |
| :--- | :--- | :--- |
| **Input** | `img: Image.Image, expected_crop_id: str` | Decoded RGB PIL image and user-specified crop identifier. |
| **Output** | `Dict[str, Any]` | Dictionary with keys: `is_match`, `verification_status`, `confidence`, `ground_truth_status`, `message`. |
| **Features Used** | Geometric Aspect Ratio only | Computes `max(w, h) / min(w, h)`. Does NOT extract deep botanical visual features, venation, or phyllotaxy. |
| **Thresholds** | Aspect ratio < 1.15 for Rice | Coarse check for non-elongated images on rice. Currently only logs a debug statement. |
| **Crops Distinguished** | None with statistical ground truth | The heuristic passes provisionally to avoid blocking valid user requests. |

---

## 3. Crop Pair Differentiation Audit

To assess whether the current system can distinguish botanical species, four key agricultural crop pairs were audited:

| Crop Pair Comparison | Botanical Differences | Can `HeuristicCropVerifier` Distinguish? | Can Gari AI Models Distinguish? | Audit Status |
| :--- | :--- | :--- | :--- | :--- |
| **Coffee vs Potato** | Coffee (*Rubiaceae*): Woody perennial, opposite leaves, pinnate venation.<br>Potato (*Solanaceae*): Herbaceous, pinnately compound leaves. | **NO** (Aspect ratio alone cannot distinguish compound potato leaflets from coffee leaves). | **NO dedicated species classifier**. If routed to Coffee model, potato is forced into coffee classes. | **UNKNOWN (UNVALIDATED)** |
| **Black Pepper vs Bell Pepper** | Black Pepper (*Piperaceae*): Climbing vine, cordate/ovate leaves with curved parallel veins.<br>Bell Pepper (*Solanaceae*): Erect herb, simple alternate elliptic leaves. | **NO** (Cordate vine leaves vs ovate herb leaves have overlapping aspect ratios). | **NO species classifier**. (Hardened only on Bell Pepper branch via 38-class OOD gate). | **UNKNOWN (UNVALIDATED)** |
| **Rice vs Maize** | Rice (*Oryza sativa*): Narrow, linear linear grass blades.<br>Maize (*Zea mays*): Broad linear leaves, prominent white midrib. | **NO** (Both are monocot Poaceae with parallel venation; macro geometry is similar in close-up crops). | **NO species classifier**. Each has its own specialist model (`Rice` vs `Maize`). | **UNKNOWN (UNVALIDATED)** |
| **Tomato vs Chili** | Tomato (*Solanaceae*): Pinnate compound leaves with serrated/lobed margins.<br>Chili (*Solanaceae*): Simple, entire-margined lanceolate leaves. | **NO** (Serration vs entire margin requires semantic contour analysis). | **NO species classifier**. | **UNKNOWN (UNVALIDATED)** |

---

## 4. Scientific Compliance Findings

1. **No False Claims**:
   - `HeuristicCropVerifier` is a **provisional syntactic guard**, NOT a scientifically validated species classification neural network.
   - Ground truth status is explicitly reported as **`UNKNOWN`** in the response dictionary.
   - Antigravity strictly refrains from claiming that color heuristics or bounding-box ratios constitute a verified crop classifier.
2. **Current System Defense**:
   - Until an independent multi-species botanical classification model (e.g. trained on 50+ Southeast Asian agricultural plant species) is trained, the primary defense against crop confusion is:
     1. **Mandatory Explicit Crop Selection** on frontend and API gateways (eliminating unguided submissions).
     2. **Total Removal of Monolithic Fallbacks** (unselected crops halt immediately).
     3. **38-Class OOD Verification** on the `Model tong` bell pepper branch.
