# GARI — CHECKPOINT INTEGRITY & INVENTORY VERIFICATION REPORT
**Audit Date:** 2026-11-20  
**Audit Scope:** Reclassification and byte-level SHA-256 verification of all physical checkpoints, registry keys, alias mappings, and object detector assets.  
**Evidence Source:** [checkpoint_integrity_verified.json](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/evidence/checkpoint_integrity_verified.json) | [GARI_CHECKPOINT_HASH_MANIFEST.csv](file:///d:/leaf-diseases-detector-main/GARI_CHECKPOINT_HASH_MANIFEST.csv)

---

## 1. Executive Summary & Inventory Taxonomy

A rigorous re-audit of the model inventory was conducted to resolve terminology imprecision. Previous documentation colloquially referred to "49 classification models." A forensic inspection of the underlying files, architectures, and tasks reveals the true composition:

| Asset Category | Checkpoint Count | Physical Storage | Target Task | Cryptographic SHA-256 Match | Operational Status |
| :--- | :---: | :--- | :--- | :---: | :---: |
| **Crop-Specific Disease Models** | **42** | `models/<Crop>/model.safetensors` | Image Classification (Disease) | **100.0% (42/42)** | **PASS** |
| **Universal / Taxonomy Models** | **3** | `models/Model tong*` | Universal Multi-Crop / GBIF Taxonomy | **100.0% (3/3)** | **PASS** |
| **Crop Detection Gates** | **2** | `models/detectors/{new,original}` | Binary Gate Classification | **100.0% (2/2)** | **PASS** |
| **Embedded Object Detectors** | **2** | `models/model tong 3`, `Model tong 5` | Object Detection Checkpoints | **100.0% (2/2)** | **PASS (Weights Verified)** |
| **Total Physical Checkpoint Dirs** | **49** | `models/*` | Mixed (Classification & Detection) | **100.0% (49/49)** | **PASS** |
| **Standalone YOLOv8 Weight File** | **1** | `models/yolov8_leaf_detector.pt` | Standalone Leaf BBox Detection | **100.0% (1/1)** | **NOT TESTED (HOLD)** |
| **Standalone RT-DETRv2 Directory** | **1** | `models/Crop/` | Transformers BBox Detection | N/A (Missing HF Class) | **UNCONFIGURED (HOLD)** |

---

## 2. Checkpoint vs Registry vs Alias Breakdown

To prevent confusion between disk assets and code abstractions:
1. **49 Physical Checkpoint Directories:** 49 separate directories in `models/` each holding a valid weight file (`model.safetensors`, `pytorch_model.bin`, or `best.pt`).
2. **51 Registry Entries (`engine.registry`):** `GariInferenceEngine.discover_models()` registers 51 keys because two physical checkpoints are double-registered with alias names:
   - `Model tong 2` AND `Model tong 2 (vip)` map to `models/Model tong 2 (vip)`.
   - `model tong 4` AND `model tong 4 (vip)` map to `models/model tong 4 (vip)`.
3. **13 Global Alias Mappings (`ALIAS_MAP`):** Dictionary mapping Vietnamese and colloquial user inputs (e.g. `"cà phê"`, `"hồ tiêu"`, `"lúa"`, `"ớt"`) to canonical English registry keys.

---

## 3. Object Detector Status: YOLOv8 and RT-DETRv2

### A. YOLOv8 Leaf Detector (`models/yolov8_leaf_detector.pt`)
- **Evidence Reference:** File `models/yolov8_leaf_detector.pt` (Size: `6,254,458 bytes`, SHA-256: `b863d08594aa7d97960fa7ea2751a44e59074092b7b51b75a1d77cb8fcba1f80`).
- **Test Method:** Attempted `import ultralytics; from ultralytics import YOLO; YOLO('models/yolov8_leaf_detector.pt')`.
- **Actual Result:** `ModuleNotFoundError: No module named 'ultralytics'`.
- **Limitation:** While the weight file exists intact on disk, the `ultralytics` package is not installed in the `.venv` runtime environment. No detector forward pass, bounding box inference, or confidence scoring has ever been executed in this environment.
- **Corrected Status:** **`NOT TESTED / HOLD`** (Downgraded from prior unsubstantiated PASS claim).

### B. RT-DETRv2 (`models/Crop/`)
- **Evidence Reference:** Directory `models/Crop/` containing `config.json` with `"model_type": "rt_detrv2"`.
- **Test Method:** Automated inspection via `engine.discover_models()`.
- **Actual Result:** Throws `Unrecognized configuration class RTDetrV2Config` when loaded as standard Transformers model.
- **Limitation:** Custom Hugging Face configuration is missing. Excluded from runtime inference via unconfigured directory filter.
- **Corrected Status:** **`UNCONFIGURED_STANDBY / HOLD`**.

---

## 4. Final Determination

| Sub-item | Evidence Reference | Test Method | Actual Result | Limitation | Status |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **49 Physical Checkpoints** | `GARI_CHECKPOINT_HASH_MANIFEST.csv` | Binary streaming SHA-256 | 49 / 49 matched exactly | 42 disease, 3 universal, 2 gate, 2 embedded detector | **PASS** |
| **YOLOv8 Execution** | `models/yolov8_leaf_detector.pt` | Python import & load attempt | `ModuleNotFoundError: ultralytics` | Dependency missing, no inference executed | **NOT TESTED (HOLD)** |
| **RT-DETRv2 Execution** | `models/Crop/` | Hugging Face config check | Unrecognized config class | HF dependency missing, excluded from engine | **HOLD** |
