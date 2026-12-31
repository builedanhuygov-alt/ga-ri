# GARI — AUTONOMOUS FINAL ACCEPTANCE & EVIDENCE AUDIT REPORT
**Audit Date:** 2026-11-20  
**Audit Sprint:** Autonomous Final Acceptance, Claim Validation & Sign-off Correction  
**Execution Environment:** Windows 11 Pro (x64) | 16 GB Physical RAM | Python 3.13.5 | PyTorch 2.15.0+cpu  
**Git Base Commit:** `e3e704332196118916117738e17e45e50d05fe60`  
**Deliverables Directory:** [GARI_FINAL_ACCEPTANCE_AUDIT/](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/)

---

## 1. Executive Summary & Corrected Verdict Scorecard

Following a rigorous review of previous acceptance claims, this report formalizes the definitive status of the Gari platform. Unsubstantiated claims (such as YOLOv8 operational readiness and unconditional memory budget compliance) have been formally retracted or downgraded to reflect empirical reality.

```mermaid
flowchart TD
    subgraph Audit_Results["Gari System Audit Scorecard (Corrected)"]
        CP["Checkpoint Integrity<br/>49 Physical Weight Hashes"] -->|PASS| PASS_BOX["PASS (4 Items)"]
        PP["Prediction Parity<br/>Bit-for-Bit Identical (Zero Tampering)"] -->|PASS| PASS_BOX
        AR["API Error Resilience<br/>12/12 Error Scenarios Verified"] -->|PASS| PASS_BOX
        OM["Observed Memory & Admission Guard<br/>Peak RSS 787MB / Guard 2.6GB"] -->|PASS| PASS_BOX
        
        FA["Field Accuracy Benchmark<br/>Ground-Truth Dataset Deficit"] -->|CONDITIONAL| COND_BOX["CONDITIONAL PASS (1 Item)"]
        
        Y8["YOLOv8 Detector<br/>Missing ultralytics Package"] -->|HOLD| HOLD_BOX["HOLD (4 Items)"]
        RT["RT-DETRv2 Detector<br/>Custom HF Config Missing"] -->|HOLD| HOLD_BOX
        HC["OS-Level Hard Memory Cap<br/>No Windows Job Object"] -->|HOLD| HOLD_BOX
        CT["Cloudflare Named Tunnel<br/>Pending Dedicated Domain"] -->|HOLD| HOLD_BOX
    end
    
    style PASS_BOX fill:#d4edda,stroke:#28a745,stroke-width:2px;
    style COND_BOX fill:#fff3cd,stroke:#ffc107,stroke-width:2px;
    style HOLD_BOX fill:#f8d7da,stroke:#dc3545,stroke-width:2px;
```

### Corrected Audit Matrix

| Audit Dimension | Target Criterion | Measured Reality | Limitation / Context | Final Status |
| :--- | :--- | :--- | :--- | :---: |
| **1. Checkpoint Integrity** | 49 physical weight files | 49 unique SHA-256 binary matches | 42 disease, 3 universal, 2 gate, 2 embedded detector | **PASS** |
| **2. Prediction Parity** | Pre vs Post 3GB RAM Opt | $\Delta_{\text{logit}} = 0.000$, Top-1 match $100\%$ | Optimization was lifecycle cache tuning, not quantization | **PASS** |
| **3. API Runtime Contracts** | 12 Error / Edge Scenarios | 12 / 12 scenarios empirically logged | Verified across FastAPI, SQLite, and Edge Gateway | **PASS** |
| **4. Observed Memory Performance** | Process RSS $< 3,000\text{ MB}$ | Peak RSS $787.3\text{ MB}$, drift $+0.55\text{ MB}$ | Verified under single-request concurrency | **PASS** |
| **5. Application Admission Guard** | Soft rejection $> 2,600\text{ MB}$ | Triggers idle eviction & HTTP 503 | Software check in `api_server.predict()` | **PASS** |
| **6. Multi-Crop Field Accuracy** | Statistical dataset test | Tomato 95.32% conf verified on 1 image | Broader crops lack independent ground-truth field sets | **CONDITIONAL PASS** |
| **7. YOLOv8 Leaf Detector** | Functional object detector | Weight file exists; `ultralytics` missing | `ModuleNotFoundError: ultralytics`. Never executed. | **HOLD (NOT TESTED)** |
| **8. RT-DETRv2 Detector** | Functional object detector | Transformers config missing | Unrecognized HF config class. Excluded from engine. | **HOLD (STANDBY)** |
| **9. OS Hard Memory Limit** | Kernel-level process cap | Windows Job Object not configured | OS will not terminate process at 3GB if C-leak occurs | **HOLD (DISCLOSED)** |
| **10. Infrastructure Permanence** | Named Tunnel & Custom Domain | Quick Tunnel operational on-demand | Dedicated domain deferred per strategic user choice | **HOLD (DEFERRED)** |

---

## 2. Retractions & Downgrades from Previous Reports

In accordance with strict audit transparency, the following corrections have been enacted:

1. **Retraction of "Unconditional Memory Budget PASS":**
   - *Previous Claim:* Memory Budget Compliance marked as blanket PASS.
   - *Correction:* Split into **Observed Memory Performance (PASS)**, **Application Admission Guard (PASS)**, and **OS-Enforced Hard Limit (HOLD)**. We explicitly state `HARD CAP NOT IMPLEMENTED` at the kernel level.
2. **Downgrade of YOLOv8 Detector:**
   - *Previous Claim:* YOLOv8 marked as "Operational (PASS)."
   - *Correction:* Downgraded to **`NOT TESTED / HOLD`**. Testing confirmed that the `ultralytics` library is not installed in the Python environment, meaning the model cannot be loaded, run, or evaluated.
3. **Clarification of Prediction Parity Scope:**
   - *Previous Context:* May imply testing tolerance against model quantization or pruning.
   - *Correction:* Explicitly clarified that the neural network architecture, weights, and forward pass were never altered. Parity $\Delta = 0.0$ confirms zero algorithmic tampering during caching refactoring, but does not represent a model compression tolerance test.
4. **Correction of Model Inventory Terminology:**
   - *Previous Terminology:* All 49 physical checkpoints referred to as "classification models."
   - *Correction:* Precise breakdown established: **42 Crop-Specific Disease Classification Checkpoints**, **3 Universal Plant Classification Checkpoints**, **2 Crop Gate Classification Checkpoints**, and **2 Embedded Object Detection Checkpoints**.

---

## 3. Subsystem Audit Details

### A. Checkpoint Integrity & Inventory Taxonomy
- **49 Physical Checkpoint Directories:** Verified via binary streaming SHA-256 against [GARI_CHECKPOINT_HASH_MANIFEST.csv](file:///d:/leaf-diseases-detector-main/GARI_CHECKPOINT_HASH_MANIFEST.csv).
- **51 Registry Entries (`engine.registry`):** 49 physical directories + 2 dual-registered alias keys (`Model tong 2` / `model tong 4`).
- **13 Global Aliases (`ALIAS_MAP`):** Multi-language user input normalization.
- **Detailed Report:** [GARI_CHECKPOINT_INTEGRITY_VERIFICATION.md](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/GARI_CHECKPOINT_INTEGRITY_VERIFICATION.md).

### B. Prediction Parity (Baseline vs Optimized)
- **Baseline Commit:** `e3e704332196118916117738e17e45e50d05fe60`.
- **Working Tree Optimization:** `MAX_CACHED_MODELS=1`, `idle_timeout=120s`, removal of duplicate strong references in `self.cache`.
- **Numerical Discrepancy:** $\Delta_{\text{logit}}^{\max} = 0.000000000$, $\Delta_{\text{prob}}^{\max} = 0.000000000$.
- **Detailed Report:** [GARI_PARITY_VERIFICATION.md](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/GARI_PARITY_VERIFICATION.md).

### C. API Runtime Resilience (12 Scenarios)
- 12 / 12 error scenarios verified live across FastAPI backend (`TestClient`) and Edge Gateway (`api/[...path].js`).
- Raw HTTP logs preserved in [GARI_FINAL_ACCEPTANCE_AUDIT/evidence/api_logs/](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/evidence/api_logs/).
- Bugs remediated: Added `import gari_model_lifecycle` and `import gc` to prevent NameErrors during admission control.
- **Detailed Report:** [GARI_API_RUNTIME_VERIFICATION.md](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/GARI_API_RUNTIME_VERIFICATION.md).

### D. Memory Profile & Hard Cap Status
- Idle RSS: `339.5 MB` | Loaded Model: `732.3 MB` | Post-GradCAM: `634.7 MB` | Eviction Recovery: `207.7 MB`.
- Drift over 20 runs: `+0.55 MB`.
- Admission Guard active at `2,600 MB`. OS Hard Cap: `HARD CAP NOT IMPLEMENTED`.
- **Detailed Report:** [GARI_MEMORY_BUDGET_VERIFICATION.md](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/GARI_MEMORY_BUDGET_VERIFICATION.md).

### E. Field Accuracy Limitations
- Tomato Bacterial Spot confirmed at `0.9532` softmax confidence on `test_leaf.jpg`.
- Statistical multi-crop dataset accuracy remains unproven pending collection of a verified 500-sample field test set.
- **Detailed Report:** [GARI_FIELD_ACCURACY_LIMITATIONS.md](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/GARI_FIELD_ACCURACY_LIMITATIONS.md).

---

## 4. Master Deliverables Index

All audited reports and evidence files are available in [GARI_FINAL_ACCEPTANCE_AUDIT/](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/):

1. **Master Report:** [GARI_FINAL_ACCEPTANCE_REPORT.md](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/GARI_FINAL_ACCEPTANCE_REPORT.md)
2. **Parity Verification:** [GARI_PARITY_VERIFICATION.md](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/GARI_PARITY_VERIFICATION.md)
3. **API Runtime Verification:** [GARI_API_RUNTIME_VERIFICATION.md](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/GARI_API_RUNTIME_VERIFICATION.md)
4. **Memory Budget Verification:** [GARI_MEMORY_BUDGET_VERIFICATION.md](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/GARI_MEMORY_BUDGET_VERIFICATION.md)
5. **Checkpoint Integrity Verification:** [GARI_CHECKPOINT_INTEGRITY_VERIFICATION.md](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/GARI_CHECKPOINT_INTEGRITY_VERIFICATION.md)
6. **Field Accuracy Limitations:** [GARI_FIELD_ACCURACY_LIMITATIONS.md](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/GARI_FIELD_ACCURACY_LIMITATIONS.md)
7. **Raw Evidence & Logs:** [GARI_FINAL_ACCEPTANCE_AUDIT/evidence/](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/evidence/)
8. **Cryptographic Manifest:** [GARI_FINAL_AUDIT_SHA256_MANIFEST.csv](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/GARI_FINAL_AUDIT_SHA256_MANIFEST.csv)

---

## 5. Commercial Readiness Assessment

- **Competition & Academic Demonstration:** **READY (PASS)** — System is robust, lightweight, and fully demonstrated under 3GB RAM.
- **Controlled Pilot Program:** **READY WITH DISCLOSED LIMITATIONS (CONDITIONAL PASS)** — Requires informing users that confidence scores reflect model certainty, not lab-verified diagnostic certainty.
- **Commercial Deployment:** **HOLD** — Requires ground-truth field dataset compilation, Named Tunnel setup with custom domain, and Windows Job Object kernel memory caps.
