# GARI — TEST QUALITY REVIEW & HARNESS METHODOLOGY AUDIT

**Status:**
- **UNIT TEST EXECUTION:** `PASS (37/37 tests passed in 1.612s)`
- **HARNESS ISOLATION:** `AUDITED`
- **LIMITATION ASSESSMENT:** `ESTABLISHED (Unit test success does NOT establish field accuracy)`

---

## 1. Executive Summary

This audit systematically reviews all 12 test suites (37 test cases) in [research/field_benchmark/tests/](file:///d:/leaf-diseases-detector-main/research/field_benchmark/tests/). It examines the testing methodology, use of test doubles (mocks vs real components), defect detection boundaries, and what passing these unit tests does and does not establish regarding Gari's field readiness.

Execution evidence is preserved in:
- [research/field_benchmark/reports/test_execution_log.txt](file:///d:/leaf-diseases-detector-main/research/field_benchmark/reports/test_execution_log.txt)
- [research/field_benchmark/reports/test_closure_log.txt](file:///d:/leaf-diseases-detector-main/research/field_benchmark/reports/test_closure_log.txt)

---

## 2. Test Suite Matrix & Detailed Quality Breakdown

| Suite File | Tests | Focus Area | Real vs Mocked Components | Defects Detectable | What It Cannot Detect |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`test_api_contract_regression.py`** | 9 | HTTP status codes, error schemas, idempotency locks, payload limits, admission control | **Real FastAPI TestClient** with real middleware; mock quota/admission thresholds | 400 bad image, 413 oversized, 503 memory/queue saturation, 409 conflict, 422 schema, 429 quota | Network transport latency, Cloudflare edge proxy routing, physical tunnel drops |
| **`test_blind_test_isolation.py`** | 2 | Isolation of ground truth during inference | **Real Runner** with synthetic fixtures | Leaking `ground_truth` into model inference inputs | Model memorization or training set contamination |
| **`test_confusion_matrix.py`** | 2 | Confusion matrix algebra, normalization, zero-division handling | Synthetic classification predictions | Off-by-one errors in matrix accumulation, label index misalignment | Non-discrete pathological symptoms, co-infections |
| **`test_data_leakage.py`** | 3 | Specimen ID cross-split isolation, temporal session overlap | Synthetic metadata records | Duplicate specimens split across train/test sets | Unrecorded specimen identity, uncataloged plants |
| **`test_dataset_schema.py`** | 3 | Pydantic field validation, required metadata enforcement | Pydantic Schema Validator | Missing GPS, missing timestamp, invalid disease labels | Inaccurate GPS coordinates, incorrect crop naming by collector |
| **`test_duplicate_detection.py`** | 5 | SHA-256 byte duplicates, empty datasets, dHash perceptual duplicates | Real PIL images & dHash hash engine | Exact duplicate uploads, near-identical repeated shutter clicks | Semantic duplicates from different angles/different days |
| **`test_invalid_images.py`** | 2 | Non-image binaries, truncated files, corrupt headers | PIL Image Parser & Benchmark Engine | Crashes on corrupt bytes, unhandled decoding exceptions | Subtly blurred or out-of-focus leaf images |
| **`test_metric_calculation.py`** | 3 | Macro/micro Precision, Recall, F1, Accuracy, balanced accuracy | Scikit-learn & custom numpy formulas | Mathematical formula bugs, division by zero on unpredicted classes | Real-world diagnostic utility or clinical agronomic impact |
| **`test_missing_labels.py`** | 2 | Benchmark behavior when ground truth is null/missing | Benchmark Metric Accumulator | Crashing on unannotated samples, computing metrics on unlabeled sets | Misidentified ground truth from human annotators |
| **`test_prediction_logging.py`** | 2 | Audit trail generation, SHA-256 checkpoint logging, CSV/JSON output | Real CSV/JSON exporters | Missing provenance metadata, non-reproducible run logs | Storage disk exhaustion, log tampering |
| **`test_reproducibility.py`** | 2 | Deterministic predictions across repeated runs on identical input | Deterministic inference stub | Non-deterministic sampling, random seed leakage | Hardware floating-point drift across different CPU architectures |
| **`test_unsupported_crop.py`** | 2 | Handling unknown crop species hints gracefully | Real crop registry lookups | 500 Internal Server Errors on unknown crops | Misidentifying similar plant species (e.g. plum vs apricot) |

---

## 3. Real vs Mock Methodology Evaluation

### 3.1 What is Real
- **FastAPI Routing & Pipeline:** `test_api_contract_regression.py` runs against the actual `api_server.app` using `starlette.testclient.TestClient`. It executes real FastAPI dependency injection, request parsing, base64 decoding, middleware error handling, and JSON serialization.
- **Perceptual Hash & Crypto:** `test_duplicate_detection.py` and `test_data_leakage.py` execute genuine SHA-256 hashing and genuine PIL image difference hashing (`dHash`).
- **Data Validation:** `test_dataset_schema.py` executes strict Pydantic model validation.
- **Real Model Harness (Standalone):** Verified via `scratch/run_real_model_integration.py` against the real `Tomato` safetensors checkpoint.

### 3.2 What is Mocked / Synthetic
- **In-Memory Images:** Test suites generate synthetic RGB PIL images (e.g. $100 \times 100$ solid colors or synthetic gradients) rather than loading 50MB raw photographs.
- **Simulated Hardware Constraints:** Memory pressure ($>2,600\text{ MB}$) and quota exhaustion are injected via mock patches (`unittest.mock.patch`) to trigger conditional branches deterministically without crashing the operating system.

---

## 4. Critical Epistemological Boundary: Unit Tests $\neq$ Field Validation

An essential finding of this technical review is that **100% passing unit tests does NOT imply model diagnostic accuracy in the field**.

```mermaid
flowchart TD
    subgraph S1["Level 1: Unit & Regression Tests (VERIFIED - PASS)"]
        T1["Test Runner & Framework"]
        T2["API Contract & Error Handling"]
        T3["Data Leakage & Duplicate Detection"]
        T4["Metric Math & Pydantic Validation"]
    end
    
    subgraph S2["Level 2: Engine-Model Integration (VERIFIED - PASS)"]
        M1["Real Tomato Safetensors Model"]
        M2["SAMA Cache Lifecycle (0 -> 1 -> 0)"]
        M3["Bit-for-Bit Hash Preservation"]
    end
    
    subgraph S3["Level 3: Field Accuracy Validation (NOT ESTABLISHED)"]
        F1["Multi-farm Field Dataset (0 Images Collected)"]
        F2["Blind Double Pathologist Ground Truth"]
        F3["Real-World Clustered Environmental Robustness"]
    end

    S1 -->|Prerequisite For| S2
    S2 -->|Prerequisite For| S3
```

- **Level 1 establishes:** The software harness is robust, handles errors gracefully, isolates data properly, and does not crash on edge cases.
- **Level 2 establishes:** The benchmark engine successfully interfaces with real production weights and preserves model integrity.
- **Level 3 establishes:** How accurately the model identifies plant diseases under natural Vietnamese agricultural conditions (lighting variation, multiple co-infections, blurred foliage, pest damage). **Level 3 is currently NOT ESTABLISHED because no field dataset has been gathered.**

---

## 5. Audit Conclusion

The 37 unit tests provide high-quality structural and regression verification for the field benchmark software suite. The harness is verified, robust, and ready for deployment once physical field datasets are acquired.
