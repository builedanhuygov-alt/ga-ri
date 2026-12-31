# GARI 3.0 — AI Model Audit (`AUDIT/AI_MODEL_AUDIT.md`)

## 1. Executive Summary
An end-to-end audit of `models/`, `gari_inference_engine.py`, `gari_crop_registry.py`, and `gari_model_lifecycle.py` resolved the historical discrepancy between 44, 45, and 51 model counts:
- **52 non-hidden directories** exist under `models/` (containing **52 weight files**: 49 `.safetensors`, 1 `.pt`, 2 `.onnx`).
- **42** are single-crop `convnext_small` disease classifiers.
- **5** are multi-crop / generalist / detection models (`Model tong`, `Model tong 2 (vip)`, `model tong 3`, `model tong 4 (vip)`, `Model tong 5`).
- **1** (`detectors/`) holds 2 detector checkpoints (`new`, `original`).
- **1** (`Crop/`) is an unconfigured ViT classifier excluded at discovery.
- **3** (`kaggle_simple`, `kaggle_trained`, `Thư mục mới`) contain no model weights.

## 2. Critical Bugs Fixed
1. **Runtime `NameError` in `gari_inference_engine.py`**: `_run_crop_disease_model_with_loaded()` referenced `model_dir_name` without defining it in scope, crashing all real ConvNeXt disease inferences (`Coffee`, `Black_Pepper`, `Rice`, `Tomato`, `Maize`). Fixed by deriving `model_dir_name` from `entry.model_dir.name`.
2. **Duplicate Registry Entries in `list_models()`**: `Model tong 2 (vip)` and `model tong 4 (vip)` were registered under two keys each, causing `/api/models` to emit duplicates. Deduplicated `list_models()` by `entry.crop_id`.
3. **Missing Runtime Dependencies**: Installed `timm` (`1.0.32`) and `onnxruntime` (`1.32.0`) required by `gari_inference_engine.py`.

## 3. Real Hardware & Inference Verification
Verified on local CPU (`torch 2.9.1+cpu`, 16 GB RAM, `max_cached=1`, `idle_timeout=120s`, `max_rss=2800 MB`) using `tools/evaluate_models.py --benchmark-sample tests/fixtures/test_leaf.jpg`:

| Model ID | Loadable | Total Latency (Load+Infer+GradCAM) | RSS Before (MB) | RSS After (MB) | Top Prediction |
|---|---:|---:|---:|---:|---|
| `Black_Pepper` | Yes | 1195.08 ms | 346.83 | 741.74 | `Healthy` (0.8217) |
| `Coffee` | Yes | 988.86 ms | 723.05 | 788.09 | `Healthy` (0.6308) |
| `Maize` | Yes | 1002.02 ms | 769.90 | 779.70 | `Healthy` (0.3296) |
| `Rice` | Yes | 965.88 ms | 752.20 | 781.47 | `Healthy` (0.7049) |
| `Tomato` | Yes | 1025.91 ms | 753.27 | 780.46 | `Healthy` (0.4917) |

## 4. Validation Limitations
- No independent held-out field dataset was present in the repository for all 42 crops; therefore, models without independent field validation are explicitly classified as `Available` rather than `Production-approved` in `AUDIT/MODEL_REGISTRY.md`.
- `tools/evaluate_models.py --dataset <dir> --crop <id>` is ready to compute Accuracy, Macro-Precision, Macro-Recall, Macro-F1, Confusion Matrix, and ECE calibration error whenever an independent ImageFolder dataset is supplied.
