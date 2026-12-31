# GARI — BLACK PEPPER VS BELL PEPPER FIXTURE GROUND TRUTH AUDIT

**Workspace:** `D:\leaf-diseases-detector-main`  
**Branch:** `feature/crop-scope-gate`  
**Date:** 2026-11-22  
**Audit Objective:** Disambiguate Ground Truth for Pepper Fixtures  
**Budget Expended:** Exactly 0 VND  

---

## 1. Executive Summary

An audit of `test_fixtures_colab/pepper_healthy.jpg` and `pepper_bacterial_spot.jpg` confirmed a fundamental botanical ambiguity that previously corrupted diagnostic benchmark claims:

- **Empirical Botanical Finding:** The test fixture `test_fixtures_colab/pepper_healthy.jpg` is a $256 \times 256$ crop originating from the **PlantVillage dataset**, corresponding to class `Pepper,_bell___healthy`.
- **Botanical Taxonomy:**
  - **Bell Pepper:** *Capsicum annuum var. grossum* (Family: **Solanaceae** / Họ Cà). Herbaceous nightshade plant.
  - **Black Pepper:** *Piper nigrum* (Family: **Piperaceae** / Họ Hồ tiêu). Perennial woody climbing vine.
- **The Ground Truth Error:** The image `pepper_healthy.jpg` was previously used to evaluate the **Black Pepper (*Piper nigrum*)** specialist ConvNeXt model. When the Black Pepper specialist processed this Bell Pepper image, it predicted `Healthy` with $82.17\%$ confidence. This was a **cross-crop false acceptance**, silently masking species confusion due to the English word "pepper".

---

## 2. Technical Evidence & Image Forensics

### 2.1. File Properties & Dimensions
- Path: `test_fixtures_colab/pepper_healthy.jpg`
- Dimensions: $256 \times 256$ pixels (Exact PlantVillage canonical preprocessing dimension)
- Color Mode: RGB, JPEG format, EXIF tags stripped.
- Path: `test_fixtures_colab/pepper_bacterial_spot.jpg`
- Dimensions: $256 \times 256$ pixels

### 2.2. Model Predictions on Model tong (ViT-Base PlantVillage)
Running `Model tong` on `test_fixtures_colab/pepper_healthy.jpg`:
- Top-1 Class: `Pepper,_bell___healthy` (**88.75%** Softmax probability)
- Top-2 Class: `Pepper,_bell___Bacterial_spot` (8.13% Softmax probability)
- Cumulative Bell Pepper Probability: **96.88%**
- Tomato Probability: 0.12%
- Potato Probability: 0.08%

The image is indisputably a **Bell Pepper (*Capsicum annuum*)**. It shares zero botanical phylogenetic relation to Black Pepper (*Piper nigrum*), which is an entirely different plant order (*Piperales* vs. *Solanales*).

---

## 3. Disambiguation & Fixture Governance Actions

To eliminate all ambiguity and prevent silent cross-crop substitution:

1. **Explicit Canonical Copies Created:**
   - `test_fixtures_colab/bell_pepper_healthy.jpg`: Labeled explicitly as *Capsicum annuum var. grossum*.
   - `test_fixtures_colab/bell_pepper_bacterial_spot.jpg`: Labeled explicitly as *Capsicum annuum var. grossum*.
2. **Legacy Fixture Deprecation:**
   - `pepper_healthy.jpg` and `pepper_bacterial_spot.jpg` are retained solely for backward compatibility with existing legacy scripts, but are strictly documented as Bell Pepper in `test_fixtures_colab/FIXTURE_MANIFEST.json`.
3. **Exclusion from Black Pepper Accuracy Claims:**
   - `pepper_healthy.jpg` is **strictly excluded** from any evaluation or benchmarking of `models/Black_Pepper` (*Piper nigrum*).
   - In benchmark reports, Black Pepper fixture status is explicitly marked as `UNKNOWN / FIXTURE_ABSENT` unless verified *Piper nigrum* leaves from field plantations (e.g. Gia Lai, Dak Lak, Binh Phuoc) are collected and verified.
4. **Crop Scope Gate Separation:**
   - `gari_crop_registry.py` strictly separates `bell_pepper` (Ớt chuông, routed to Model tong) from `black_pepper` (Hồ tiêu, routed to `models/Black_Pepper`).
   - Declaring crop alias "pepper" or "ớt" without qualification triggers `CROP_UNCONFIRMED` to force the user to disambiguate between Ớt chuông, Hồ tiêu, and Ớt cay.

---

## 4. Verification Check

| Fixture Name | True Botanical Species | Valid Evaluated Crop | Prohibited Evaluated Crop | Benchmark Status |
| :--- | :--- | :--- | :--- | :--- |
| `bell_pepper_healthy.jpg` | *Capsicum annuum var. grossum* | `bell_pepper` (Ớt chuông) | `black_pepper` (Hồ tiêu) | **VALIDATED** |
| `bell_pepper_bacterial_spot.jpg` | *Capsicum annuum var. grossum* | `bell_pepper` (Ớt chuông) | `black_pepper` (Hồ tiêu) | **VALIDATED** |
| `pepper_healthy.jpg` (legacy) | *Capsicum annuum var. grossum* | `bell_pepper` (Ớt chuông) | `black_pepper` (Hồ tiêu) | **AMBIGUOUS (USE EXPLICIT NAME)** |
| `black_pepper_fixture` | *Piper nigrum* | `black_pepper` (Hồ tiêu) | N/A | **FIXTURE ABSENT (DO NOT CLAIM 100%)** |
