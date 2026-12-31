# GARI — TARGETED VERIFICATION & CLOSURE REPORT

**Auditor / Roles:** Senior QA Engineer, ML Infrastructure Engineer, Independent Technical Auditor  
**Date:** 2026-11-20  
**Repository Working Tree:** `d:\leaf-diseases-detector-main`  
**Git HEAD Commit:** `e3e704332196118916117738e17e45e50d05fe60`  
**Execution Runtime:** Python 3.13.5 (`.venv`), PyTorch 2.15.0+cpu, Windows 11 (16 GB RAM)

---

## 1. Executive Summary & Required Statuses

This audit concludes the targeted verification sprint for the Gari Field Benchmark implementation. All remaining technical discrepancies, contract mismatches, and validation gaps identified during prior reviews have been resolved and verified with empirical execution evidence.

In strict compliance with technical honesty standards, the evaluation distinguishes between software harness readiness, model integration verification, statistical planning, and empirical field accuracy:

| Evaluation Dimension | Verification Status | Basis of Determination |
| :--- | :--- | :--- |
| **API CONTRACT** | **`PASS`** | 9/9 HTTP contract regression tests pass; 413 error code unified across backend and edge proxy. |
| **LEAKAGE DETECTOR** | **`PASS (Infrastructure)`**<br>**`HOLD (Field Data)`** | Multi-level isolation (specimen, session, location, SHA-256, dHash) verified in unit tests; empirical field data currently unavailable (0 images). |
| **REAL MODEL INTEGRATION** | **`PASS`** | Real `Tomato` safetensors model executed end-to-end; weights 100% unmodified (SHA-256 identical); SAMA cache lifecycle (0 $\to$ 1 $\to$ 0) verified. |
| **SAMPLE SIZE JUSTIFICATION**| **`PROVISIONAL`** | 550 images/crop is valid under naive i.i.d. assumptions; clustering design effect ($DEFF \approx 2.35$) and multiclass imbalance require stratified protocol. |
| **UNIT TESTS** | **`PASS`** | 37/37 automated unit and integration tests passing in 1.612s across 12 distinct test suites. |
| **FIELD DATASET** | **`NOT AVAILABLE`** | No physical orchard/field images currently exist in `research/field_benchmark/data/`. |
| **FIELD VALIDATION** | **`NOT ESTABLISHED`** | Real-world diagnostic accuracy under Vietnamese field conditions cannot be established without genuine field data. |

---

## 2. API Contract Resolution & Regression Verification

### 2.1 Root Cause of the 400 vs 413 Discrepancy
Prior audits identified an inconsistency:
- RFC 9110 Section 15.5.14 and Edge Proxy `api/[...path].js` specify HTTP 413 (*Content Too Large / Payload Too Large*) when an upload exceeds the 15 MB limit.
- `api_server.py` at line 4426 (`/api/predict` multipart form) and line 4876 (`/api/predict` JSON base64) previously executed:
  ```python
  raise HTTPException(status_code=400, detail="Ảnh tải lên quá lớn (> 15MB)...")
  ```
- This resulted in backend status 400 while edge proxies and contract specifications expected 413.

### 2.2 Minimal Safe Remediation
The smallest safe change was applied directly to [api_server.py](file:///d:/leaf-diseases-detector-main/api_server.py):
- Lines 4426 and 4876 updated to `status_code=413` (using `status.HTTP_413_REQUEST_ENTITY_TOO_LARGE`).
- Error messages and response schemas were preserved identically.
- No other logic, route, or dependency was altered.

### 2.3 Automated Regression Verification
The regression test suite in [research/field_benchmark/tests/test_api_contract_regression.py](file:///d:/leaf-diseases-detector-main/research/field_benchmark/tests/test_api_contract_regression.py) was executed via `starlette.testclient.TestClient` against the live FastAPI application:

```text
[API REGRESSION SUITE EXECUTION]
test_corrupted_image_returns_400                     ... PASS (HTTP 400, "Không thể đọc dữ liệu ảnh")
test_empty_image_payload_returns_400                ... PASS (HTTP 400, "Dữ liệu ảnh trống")
test_oversized_payload_returns_413                  ... PASS (HTTP 413, "Ảnh tải lên quá lớn (> 15MB)")
test_memory_pressure_rejection_returns_503          ... PASS (HTTP 503, "Máy chủ đang trong tình trạng tải bộ nhớ cao")
test_queue_saturation_returns_503                   ... PASS (HTTP 503, "Hệ thống đang bận")
test_idempotency_conflict_returns_409               ... PASS (HTTP 409, "Yêu cầu chẩn đoán này đang được xử lý")
test_idempotency_payload_mismatch_returns_422       ... PASS (HTTP 422, "Idempotency-Key đã được sử dụng")
test_quota_exhausted_returns_429                    ... PASS (HTTP 429, "Hạn mức chẩn đoán miễn phí hôm nay đã hết")
test_health_check_returns_200                       ... PASS (HTTP 200, "healthy")
----------------------------------------------------------------------
Ran 9 tests in 0.602s — OK
```

Full details documented in [GARI_API_CONTRACT_CLOSURE.md](file:///d:/leaf-diseases-detector-main/GARI_API_CONTRACT_CLOSURE.md).

---

## 3. Data Leakage & Duplicate Detection Framework

The audit framework in [research/field_benchmark/analysis/leakage_detector.py](file:///d:/leaf-diseases-detector-main/research/field_benchmark/analysis/leakage_detector.py) provides multi-level isolation checking:

```mermaid
flowchart LR
    subgraph Metadata_Isolation["1. Spatiotemporal & Metadata Isolation"]
        S1["specimen_id Overlap Check"]
        S2["collection_session_id Temporal Check"]
        S3["collection_location_id Spatial Check"]
        S4["missing_metadata Isolation"]
    end

    subgraph Pixel_Isolation["2. Cryptographic & Perceptual Check"]
        P1["SHA-256 Exact Duplicate Check"]
        P2["64-bit dHash Perceptual Screening"]
    end

    Metadata_Isolation --> Audit_Report["Audit Summary & Isolation Matrix"]
    Pixel_Isolation --> Audit_Report
```

### 3.1 Perceptual Duplicate Screening Protocol
- **Algorithm:** 64-bit difference hash (`dHash`), inspecting horizontal pixel intensity gradients.
- **Hamming Threshold:** Pairs with $\text{Hamming Distance} \le 10$ bits flagged as candidates.
- **Zero Automated Deletion:** In accordance with botanical diagnostic standards, the detector strictly outputs an advisory recommendation (`requires_human_pathologist_review: True`). Co-occurring leaves on the same tree can display near-identical lesion patterns; automatic deletion would distort pathogen severity frequency.
- **Empty Dataset Safety:** Handled cleanly with `EMPTY_DATASET` flag rather than throwing uncaught index exceptions.

Full details documented in [GARI_DATA_LEAKAGE_VERIFICATION.md](file:///d:/leaf-diseases-detector-main/GARI_DATA_LEAKAGE_VERIFICATION.md).

---

## 4. Real Model Integration & Zero-Drift Weight Verification

The benchmark engine was integrated and tested against production model weights using [scratch/run_real_model_integration.py](file:///d:/leaf-diseases-detector-main/scratch/run_real_model_integration.py):

### 4.1 Test Artifacts & Provenance
- **Model Target:** `Tomato` (`models/Tomato/model.safetensors`, 98,963,202 bytes).
- **Test Fixture:** `test_leaf.jpg` (256x256 RGB, 48,154 bytes, SHA-256 `3320c467...`).
- **Checkpoint SHA-256 (Pre-Run):** `0549a2270fcb4de69aac2c249ac905f8cde4dbc514cab807626b1826ecb63b4f`
- **Checkpoint SHA-256 (Post-Run):** `0549a2270fcb4de69aac2c249ac905f8cde4dbc514cab807626b1826ecb63b4f`
- **Weight Drift:** **0 bits (Exact Match: TRUE)**.

### 4.2 Diagnostic & SAMA Lifecycle Telemetry
- **Top-1 Prediction:** `Bacterial_spot` (`Bệnh đốm vi khuẩn`), confidence: `0.9532` (95.32%).
- **Top 5 Ranking:**
  1. `Bacterial_spot`: 95.32%
  2. `Late_blight`: 0.68%
  3. `Early_blight`: 0.60%
  4. `Verticillium_wilt`: 0.55%
  5. `Target_spot`: 0.54%
- **End-to-End Latency:** 1,318.73 ms.
- **SAMA Cache State:**
  - Initial: `active_cached_models = 0`
  - During Inference: `active_cached_models = 1` (`Tomato` resident)
  - Post-Unload: `active_cached_models = 0` (clean eviction)
- **Benchmark Engine Wrapper:** Verified with `BenchmarkEngine.run_single('Tomato', 'test_leaf.jpg')` yielding identical results.

Full details documented in [GARI_REAL_MODEL_INTEGRATION_REPORT.md](file:///d:/leaf-diseases-detector-main/GARI_REAL_MODEL_INTEGRATION_REPORT.md) and [research/field_benchmark/reports/real_model_integration_result.json](file:///d:/leaf-diseases-detector-main/research/field_benchmark/reports/real_model_integration_result.json).

---

## 5. Statistical Sample Size Audit & Design Effect

The independent review in [GARI_SAMPLE_SIZE_REVIEW.md](file:///d:/leaf-diseases-detector-main/GARI_SAMPLE_SIZE_REVIEW.md) evaluated the planning figure of 550 images per crop:

1. **Naive i.i.d. Derivation:**
   $$N_{\text{i.i.d.}} = \frac{1.96^2 \cdot 0.85 \cdot 0.15}{0.03^2} \approx 545\text{ images}$$
   Satisfies $\pm 3.0\%$ margin of error at 95% confidence **only under independent random sampling**.
2. **Agricultural Survey Design Effect ($DEFF$):**
   Agricultural collection clusters multiple leaves per plant/session ($m \approx 10$, $\rho \approx 0.15$):
   $$DEFF = 1 + (m - 1)\rho = 1 + 9 \times 0.15 = 2.35$$
   $$N_{\text{eff}} = \frac{550}{2.35} \approx \mathbf{234\text{ effective independent images}}$$
   Actual margin of error expands from $\pm 3.0\%$ to $\pm 4.57\%$. To achieve $N_{\text{eff}} = 550$, required raw images $N = 1,293$.
3. **Class Imbalance Distortion:**
   For high-complexity models (e.g. Tomato with 10 classes), pathogens with 2%–4% field prevalence yield $<30$ samples, making class-level recall statistically fragile.
4. **Resolution:**
   The 550-image figure is classified as **`PROVISIONAL`**. A stratified sampling protocol requiring $\ge 50$ samples per disease class and $m \le 3$ leaves per plant is established for future data gathering.

---

## 6. Test Suite Quality & Methodology Review

All 12 test modules across 37 test cases in [research/field_benchmark/tests/](file:///d:/leaf-diseases-detector-main/research/field_benchmark/tests/) were executed and validated:

```text
[FIELD BENCHMARK TEST SUITE SUMMARY]
- test_api_contract_regression.py   (9 tests)  -> PASS
- test_blind_test_isolation.py       (2 tests)  -> PASS
- test_confusion_matrix.py           (2 tests)  -> PASS
- test_data_leakage.py               (3 tests)  -> PASS
- test_dataset_schema.py             (3 tests)  -> PASS
- test_duplicate_detection.py        (5 tests)  -> PASS
- test_invalid_images.py             (2 tests)  -> PASS
- test_metric_calculation.py         (3 tests)  -> PASS
- test_missing_labels.py             (2 tests)  -> PASS
- test_prediction_logging.py         (2 tests)  -> PASS
- test_reproducibility.py            (2 tests)  -> PASS
- test_unsupported_crop.py           (2 tests)  -> PASS
----------------------------------------------------------------------
Total: 37 passed in 1.612s (OK)
```

### Critical Boundary
Passing all 37 tests confirms the computational and structural integrity of the benchmarking software harness. It **does not** prove that Gari's neural network models will achieve high accuracy when deployed in Vietnamese farms, which can only be established through empirical field trials.

Full details documented in [GARI_TEST_QUALITY_REVIEW.md](file:///d:/leaf-diseases-detector-main/GARI_TEST_QUALITY_REVIEW.md).

---

## 7. Change Management & Production Impact

### 7.1 Tracked Code Modification
Only a single tracked file was modified during this sprint:
- **File:** [api_server.py](file:///d:/leaf-diseases-detector-main/api_server.py)
- **Lines changed:** 2 lines (4426 and 4876)
- **Diff:**
  ```diff
  - raise HTTPException(status_code=400, detail="Ảnh tải lên quá lớn (> 15MB)...")
  + raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Ảnh tải lên quá lớn (> 15MB)...")
  ```

### 7.2 Untracked Artifacts Added
All testing code and documentation are strictly isolated in `research/field_benchmark/` and markdown audit reports:
- [GARI_API_CONTRACT_CLOSURE.md](file:///d:/leaf-diseases-detector-main/GARI_API_CONTRACT_CLOSURE.md)
- [GARI_DATA_LEAKAGE_VERIFICATION.md](file:///d:/leaf-diseases-detector-main/GARI_DATA_LEAKAGE_VERIFICATION.md)
- [GARI_REAL_MODEL_INTEGRATION_REPORT.md](file:///d:/leaf-diseases-detector-main/GARI_REAL_MODEL_INTEGRATION_REPORT.md)
- [GARI_SAMPLE_SIZE_REVIEW.md](file:///d:/leaf-diseases-detector-main/GARI_SAMPLE_SIZE_REVIEW.md)
- [GARI_TEST_QUALITY_REVIEW.md](file:///d:/leaf-diseases-detector-main/GARI_TEST_QUALITY_REVIEW.md)
- [GARI_TARGETED_VERIFICATION_REPORT.md](file:///d:/leaf-diseases-detector-main/GARI_TARGETED_VERIFICATION_REPORT.md)
- Test results & logs: `research/field_benchmark/reports/`

### 7.3 Production Zero-Impact Certification
- **No Git commits or pushes were made.**
- **No production deployments (Vercel, Cloudflare, Host) were triggered.**
- **No model weights or safetensors were modified, fine-tuned, or quantized.**
- **No Windows automatic startup or background services were enabled.**

---

## 8. Final Sign-off & Roadmap

The targeted verification phase is complete. The Gari AI Worker repository possesses:
1. An unambiguous, RFC-compliant, fully tested API error contract.
2. An audited leakage detection engine ready for field manifests.
3. An inference engine with verified bit-for-bit weight preservation and single-model memory lifecycle control.
4. A scientifically grounded sample size justification accounting for agricultural clustering effects.
5. A passing 37-test automated verification suite.

**Immediate Next Phase:** Field data collection in collaboration with agricultural field stations, gathering stratified image sets with dual-pathologist annotations before executing the field benchmark.
