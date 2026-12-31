# GARI — CRITICAL AUDIT: CROP ALIASES & TAXONOMIC RESOLUTION

## 1. Executive Summary & Audit Context

In agricultural diagnosis, lexical ambiguity in common names creates severe cross-species misrouting risks. Specifically, the English term **"pepper"** encompasses three radically different botanical entities:
1. **Black Pepper** (*Piper nigrum* - family Piperaceae, Hồ tiêu).
2. **Bell Pepper / Sweet Pepper** (*Capsicum annuum var. grossum* - family Solanaceae, Ớt chuông).
3. **Chili Pepper / Hot Pepper** (*Capsicum frutescens/annuum* - family Solanaceae, Ớt cay).

This audit evaluates the alias mappings in `gari_crop_registry.py`, identifies ambiguity risks, and documents the remediation implemented.

---

## 2. Alias Mapping Vulnerability Analysis

### 2.1. The "Pepper" Ambiguity Trap
In the preliminary implementation of `CANONICAL_CROPS["black_pepper"]["aliases"]`:
```python
"aliases": [
    "black_pepper", "black pepper", "hồ tiêu", "ho tieu", "tiêu",
    "hồ_tiêu", "ho_tieu", "piper nigrum", "pepper"  # <-- VULNERABILITY
]
```
- **The Problem**: A user querying or submitting `"pepper"` in an English-language context (or an API client sending `crop="pepper"`) was silently and arbitrarily mapped to Vietnamese Black Pepper (*Piper nigrum*).
- **The Risk**: If an international grower or an English speaker submitting a Bell Pepper or Chili leaf passes `crop="pepper"`, the request was routed into `models/Black_Pepper` (ConvNeXt-Small). The model, having only black pepper classes (`Healthy`, `leaf_blight`, `yellow_mottle_virus`), would misdiagnose the bell pepper leaf as a black pepper disease.

### 2.2. The Chili vs Bell Pepper Separation
- PlantVillage contains Bell Pepper (*Capsicum annuum var. grossum*), which has only two classes: `Bacterial_spot` and `healthy`.
- In Vietnam and Southeast Asia, Hot Chili (*Capsicum frutescens*) suffers primarily from Anthracnose (*Colletotrichum capsici*) and Bacterial Wilt (*Ralstonia solanacearum*).
- Mapping hot pepper or chili aliases (`"ot"`, `"ot cay"`, `"hot pepper"`) to bell pepper causes lethal false negatives for anthracnose.

---

## 3. Disambiguation Architecture & Remediation

To eliminate ambiguity while maintaining rich synonyms for agricultural users, `gari_crop_registry.py` was refactored:

### 3.1. Ambiguous Aliases Quarantined (`AMBIGUOUS_CROP_ALIASES`)
An explicit rejection dictionary was established for terms that cannot be mapped deterministically:
```python
AMBIGUOUS_CROP_ALIASES: Dict[str, str] = {
    "pepper": "Từ khóa 'pepper' không đủ rõ ràng. Vui lòng chọn cụ thể: Hồ tiêu (black_pepper), Ớt chuông (bell_pepper), hoặc Ớt cay (chili).",
    "peppers": "Từ khóa 'peppers' không đủ rõ ràng. Vui lòng chọn cụ thể: Hồ tiêu (black_pepper), Ớt chuông (bell_pepper), hoặc Ớt cay (chili).",
    "capsicum": "Từ khóa 'capsicum' bao gồm cả ớt chuông và ớt cay. Vui lòng chỉ định cụ thể 'bell_pepper' hoặc 'chili'."
}
```
In `resolve_canonical_crop(crop_input)`:
- Any input matching `AMBIGUOUS_CROP_ALIASES` immediately returns `None`.
- In `predict()`, `None` halts the pipeline with `validation_state: CROP_UNCONFIRMED` and `quota_deducted: False`.

### 3.2. Authoritative Unambiguous Taxonomic Mappings

| Target Canonical Crop | Scientific Taxonomy | Unambiguous Vietnamese Aliases | Unambiguous English Aliases | Routing Target |
| :--- | :--- | :--- | :--- | :--- |
| **`black_pepper`** | *Piper nigrum* | `"hồ tiêu"`, `"ho tieu"`, `"tiêu"`, `"tieu"`, `"hồ_tiêu"`, `"ho_tieu"`, `"tiêu đen"` | `"black_pepper"`, `"black pepper"`, `"piper nigrum"` | `models/Black_Pepper` (`convnext_small`) |
| **`bell_pepper`** | *Capsicum annuum var. grossum* | `"ớt chuông"`, `"ot chuong"`, `"ớt ngọt"`, `"ot ngot"` | `"bell_pepper"`, `"bell pepper"`, `"sweet_pepper"`, `"sweet pepper"`, `"pepper_bell"` | `models/Model tong` (Scoped + OOD Gate) |
| **`chili`** | *Capsicum frutescens / annuum* | `"ớt cay"`, `"ot cay"`, `"ớt chỉ thiên"`, `"ot chi thien"`, `"ớt hiểm"`, `"ot hiem"`, `"ớt"`, `"ot"` | `"chili"`, `"chilli"`, `"hot pepper"`, `"hot_pepper"`, `"chili pepper"`, `"chili_pepper"` | **UNSUPPORTED_CROP** (0 Quota) |

---

## 4. Test Verification Matrix

The alias behavior was validated with automated test cases:

```
[PASS] TC-14: Ambiguous Pepper vs Unambiguous Crops  (1677.2 ms)
[PASS] TC-18: Ambiguous 'pepper' Input Halts Gate    (  10.7 ms)
[PASS] TC-19: Unambiguous Specific English Aliases   (   0.0 ms)
```

### Assertions Verified:
1. `resolve_canonical_crop("pepper") is None` $\rightarrow$ **PASS**.
2. `resolve_canonical_crop("black pepper")["crop_id"] == "black_pepper"` $\rightarrow$ **PASS**.
3. `resolve_canonical_crop("hồ tiêu")["crop_id"] == "black_pepper"` $\rightarrow$ **PASS**.
4. `resolve_canonical_crop("sweet pepper")["crop_id"] == "bell_pepper"` $\rightarrow$ **PASS**.
5. `resolve_canonical_crop("hot pepper")["crop_id"] == "chili"` $\rightarrow$ **PASS**.
6. `engine.predict(img, crop_id="pepper")` yields `CROP_UNCONFIRMED` and `quota_deducted == False` $\rightarrow$ **PASS**.
