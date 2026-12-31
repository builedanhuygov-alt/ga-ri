# GARI — REAL MODEL INTEGRATION & WEIGHT INTEGRITY REPORT

**Status:**
- **REAL MODEL INTEGRATION:** `PASS`
- **WEIGHT INTEGRITY (BIT-FOR-BIT):** `PASS (SHA-256 Unchanged)`
- **SAMA CACHE LIFECYCLE:** `PASS (0 -> 1 -> 0 Eviction Verified)`

---

## 1. Objective & Scope

Previous benchmark verification utilized mock pipelines and synthetic tensor fixtures to validate engine harnesses. This gate directly links the field benchmark engine [research/field_benchmark/benchmark_engine/engine.py](file:///d:/leaf-diseases-detector-main/research/field_benchmark/benchmark_engine/engine.py) to a live production model checkpoint and verifies:
1. End-to-end execution of `GariInferenceEngine.predict()` using real weights.
2. Complete preservation of model weights (exact SHA-256 hash match pre- and post-run).
3. Memory and SAMA (Single Active Model Architecture) cache lifecycle during inference.
4. Correct generation of disease diagnosis labels, confidence scores, and Vietnamese localization.

---

## 2. Test Environment & Artifact Specifications

The test was executed via [scratch/run_real_model_integration.py](file:///d:/leaf-diseases-detector-main/scratch/run_real_model_integration.py) under the active runtime:

| Parameter | Specification / Observed Value |
| :--- | :--- |
| **Python Environment** | Python 3.13.5 (`.venv`), PyTorch 2.15.0+cpu |
| **Model Asset Target** | `Tomato` (`models/Tomato/model.safetensors`) |
| **Model Size** | 98,963,202 bytes (94.38 MB) |
| **Checkpoint SHA-256 (Pre-Test)** | `0549a2270fcb4de69aac2c249ac905f8cde4dbc514cab807626b1826ecb63b4f` |
| **Checkpoint SHA-256 (Post-Test)** | `0549a2270fcb4de69aac2c249ac905f8cde4dbc514cab807626b1826ecb63b4f` |
| **Weight Modification** | **None** (`hash_before == hash_after` is `TRUE`) |
| **Input Fixture** | `test_leaf.jpg` (256x256 RGB, 48,154 bytes) |
| **Fixture SHA-256** | `3320c46706d434c028aa93fde868140c48604a328844f2b1c553d020bdc9db06` |
| **Execution Output** | [research/field_benchmark/reports/real_model_integration_result.json](file:///d:/leaf-diseases-detector-main/research/field_benchmark/reports/real_model_integration_result.json) |

---

## 3. Real Inference & Benchmark Engine Execution

### 3.1 Direct `GariInferenceEngine.predict` Execution
The inference engine was initialized with `ModelLifecycleManager(max_cached_models=1)`:
- **Inference Mode:** `manual` (crop hint: `Tomato`).
- **End-to-End Latency:** 1,318.73 ms (includes disk read, model loading into CPU memory, preprocessing, forward pass, and softmax).
- **Predictions Generated:**
  - **Top-1 Class:** `Bacterial_spot`
  - **Vietnamese Label:** `Bệnh đốm vi khuẩn`
  - **Confidence:** `0.953200` (95.32%)
  - **Top-5 Distribution:**
    1. `Bacterial_spot`: 95.32%
    2. `Late_blight`: 0.68%
    3. `Early_blight`: 0.60%
    4. `Verticillium_wilt`: 0.55%
    5. `Target_spot`: 0.54%

### 3.2 SAMA Memory Cache Transition
The SAMA cache lifecycle was monitored at each step of the inference workflow:
- **Prior to inference:** `active_models = 0` (clean baseline).
- **During inference:** `active_models = 1` (`models/Tomato` loaded in RAM).
- **Post-inference eviction:** `active_models = 0` (evicted cleanly via `lifecycle.unload_all()`).

### 3.3 BenchmarkEngine Direct Verification
The benchmark engine was tested directly via:
```python
engine = BenchmarkEngine()
res = engine.run_single(crop_species="Tomato", image_path="test_leaf.jpg")
```
- **Observed Result:** Returned identical top-1 prediction `Bacterial_spot` with confidence `0.9532`.
- **Metadata Logging:** Automatically attached `checkpoint_sha256 = 0549a227...` and confirmed gate status `PASSED` in 1,122.24 ms.

---

## 4. Checkpoint Non-Modification Proof

To verify strict compliance with the core constraint (**No retraining, fine-tuning, quantization, or weight modification**):

```text
Pre-Execution SHA-256:  0549a2270fcb4de69aac2c249ac905f8cde4dbc514cab807626b1826ecb63b4f
Post-Execution SHA-256: 0549a2270fcb4de69aac2c249ac905f8cde4dbc514cab807626b1826ecb63b4f
Exact Match:            TRUE
Bit Drift:              0 bits
```

---

## 5. Audit Conclusion

The integration between the field benchmark suite and Gari's actual production inference engine is fully operational. Real model checkpoints load lazily, infer accurately, yield localized output, evict completely from cache, and remain bit-for-bit identical on disk.
