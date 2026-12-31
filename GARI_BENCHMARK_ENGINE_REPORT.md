# GARI — BENCHMARK ENGINE ARCHITECTURE & TECHNICAL REPORT
**Document Reference:** `GARI-BENCHMARK-ENGINE-REP-V1`  
**Author Authority:** Computer Vision Engineer & Senior ML Research Engineer  
**Engine Package Path:** [research/field_benchmark/benchmark_engine/](file:///d:/leaf-diseases-detector-main/research/field_benchmark/benchmark_engine/)  
**Component Modules:** `data_loader.py`, `rejection_gate.py`, `engine.py`, `runner.py`

---

## 1. Engine Architectural Overview

The Gari Benchmark Engine provides a decoupled, reproducible, and non-destructive execution harness that bridges standardized dataset manifests with the active Gari inference core. It operates strictly as an observational evaluation harness: it reads checkpoint weights and models without altering architectures, fine-tuning weights, or modifying runtime state.

```
                      [Field Dataset Manifest (.csv / .json)]
                                         │
                                         ▼
                                [FieldDataLoader]
                       (Schema validation & split filtering)
                                         │
                                         ▼
                            [BenchmarkRejectionGate]
                (Unsupported crops, invalid files, payload size)
                                         │
                        ┌────────────────┴────────────────┐
                        │ (Rejected)                      │ (Admitted)
                        ▼                                 ▼
              [Log Rejection Reason]             [BenchmarkEngine]
                                               (Loads via GariInferenceEngine)
                                                          │
                                                          ▼
                                                [Run PyTorch Forward Pass]
                                                          │
                                                          ▼
                                               [Record Raw Telemetry]
                                            (Logits, Latency, SHA-256)
                                                          │
                                                          ▼
                                             [BenchmarkRunner Exporter]
                                            ├── predictions.csv
                                            ├── predictions.jsonl
                                            └── summary_metrics.json
```

---

## 2. Component Specifications

### 2.1 Data Loader (`data_loader.py`)
* **Functionality:** Reads manifest files in `.csv` or `.json` format, converts raw records into strongly-typed `FieldImageMetadata` dataclass instances, and executes field validation rules.
* **Filtering Pipeline:** Supports declarative filtering by `DatasetSplit` (`Development`, `Validation`, `Blind_Test`), `LabelQualityLevel` (`Level_A`, `Level_B`, `Level_C`), and specific `crop_species`.

### 2.2 Rejection Gate (`rejection_gate.py`)
Enforces two-stage validation:
1. **Pre-Inference Gate:**
   * *Unsupported Crop Detection:* Compares the queried crop against active registry keys in `GariInferenceEngine.registry`. Rejects unmapped or unconfigured species (e.g. `Durian`) before napping neural networks.
   * *File Integrity Check:* Rejects non-existent image paths, zero-byte files, and payloads exceeding the 20 MB ceiling.
2. **Post-Inference Gate (Selective Abstention):**
   * Flags predictions where softmax confidence falls below the calibrated operating threshold ($\tau = 0.50$ by default).

### 2.3 Core Inference Engine (`engine.py`)
* **Interface:** Wraps `gari_inference_engine.GariInferenceEngine` without overriding internal caching or weight lifecycle management.
* **SAMA Compliance:** Conforms to Single-Active-Model Architecture ($\text{MAX\_CACHED\_MODELS} = 1$). Evicts previous model upon switching crops to enforce the $\le 3,000\text{ MB}$ memory ceiling.
* **Telemetry Captured:**
  * Byte-level SHA-256 checksum of the evaluated input image file.
  * Checkpoint weights SHA-256 checksum to ensure exact reproducibility against the manifest.
  * Prediction latency measured via high-resolution `time.perf_counter()`.
  * Top-1 predicted label, top-1 confidence score, and top-3 predicted candidate classes.

### 2.4 Runner Orchestrator (`runner.py`)
* **Batch Processing:** Iterates over manifest records, catches exceptions per item to prevent batch aborts, and logs detailed error strings.
* **Dual Exporters:**
  * **CSV Export:** Standard table format for immediate tabular analysis in Excel or Pandas.
  * **JSONL Export:** Line-delimited JSON containing complete prediction arrays, raw confidence distributions, and image paths.
  * **Summary JSON:** Aggregated classification metrics, ECE, Brier score, and slice breakdowns.

---

## 3. Strict Safety & Non-Destructive Invariance

1. **Zero Checkpoint Mutation:** The engine opens checkpoints with PyTorch in read-only mode (`torch.load(..., map_location='cpu')`). Zero file write operations target `models/`.
2. **Zero In-Memory Quantization:** Models execute with their native FP32 weights as preserved in the baseline freeze.
3. **No Network Telemetry:** All inference runs strictly locally on the host machine. No telemetry or images are transmitted to external endpoints.

---

## 4. Verification & Validation Evidence

The Benchmark Engine was subjected to automated unit and integration tests:
* **Prediction Telemetry Logging:** Verified in [test_prediction_logging.py](file:///d:/leaf-diseases-detector-main/research/field_benchmark/tests/test_prediction_logging.py). Successfully outputs all required headers and records in both CSV and JSONL formats.
* **Scientific Reproducibility:** Verified in [test_reproducibility.py](file:///d:/leaf-diseases-detector-main/research/field_benchmark/tests/test_reproducibility.py). Executed two consecutive evaluation passes over identical input data; verified bit-for-bit identical accuracy, Macro-F1, confusion matrix, ECE, and Brier scores.
* **Out-of-Domain Rejection:** Verified in [test_unsupported_crop.py](file:///d:/leaf-diseases-detector-main/research/field_benchmark/tests/test_unsupported_crop.py). Correctly intercepts and rejects unsupported crops without crashing the worker.
