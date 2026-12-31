# GARI — MEMORY BUDGET & HARD CAP VERIFICATION REPORT
**Audit Date:** 2026-11-20  
**Target Environment:** Windows 11 Pro (x64) | 16 GB Physical RAM | Personal Development Rig  
**Evidence Source:** [memory_audit_results.json](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/evidence/memory_audit_results.json) | [GARI_51_MODEL_MEMORY_PROFILE.csv](file:///d:/leaf-diseases-detector-main/GARI_51_MODEL_MEMORY_PROFILE.csv)

---

## 1. Executive Summary & Three-Way Memory Classification

To eliminate any ambiguity between observed runtime metrics and kernel-enforced limits, memory compliance is formally partitioned into three distinct sub-dimensions:

| Memory Sub-dimension | Target Standard | Measured Reality | Technical Mechanism | Audit Status |
| :--- | :--- | :--- | :--- | :---: |
| **1. Observed Memory Performance** | Peak RSS $< 3,000\text{ MB}$ | **$787.3\text{ MB}$** (Peak loaded) | Single-model LRU lifecycle & weak cache | **PASS** |
| **2. Application Admission Guard** | Soft admission reject $> 2.6\text{ GB}$ | **$2,600.0\text{ MB}$** (Reject $\rightarrow$ HTTP 503) | Software check in `api_server.predict()` | **PASS** |
| **3. OS-Enforced Hard Memory Limit** | Kernel-level process tree cap | **HARD CAP NOT IMPLEMENTED** | None (No Windows Job Object configured) | **HOLD** |

> [!WARNING]
> **Blanket PASS Retraction:** Gari **CANNOT** declare an unconditional blanket PASS on "Memory Budget Compliance." While observed memory remains well under 3GB during normal execution and application admission control successfully rejects jobs when simulated above 2.6GB, there is **NO** operating-system-level mechanism (such as a Windows Job Object) to enforce a hard cap. If an unhandled C-extension leak occurs, the OS will not terminate the worker tree at 3,000 MB.

---

## 2. Empirical Memory Performance Data

Live measurements recorded in [memory_audit_results.json](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/evidence/memory_audit_results.json):

1. **Idle Worker RSS:** `339.5 MB` (FastAPI, PyTorch runtime initialized).
2. **Engine Initialized RSS:** `346.5 MB` (All 49 checkpoints discovered in registry).
3. **Loaded Model RSS:** `732.3 MB` (ConvNeXt-Small loaded on CPU).
4. **Post-Inference Active RSS:** `571.3 MB`.
5. **Post Grad-CAM Localization RSS:** `634.7 MB` (Full heatmap and bounding box calculation).
6. **20-Run Inference Memory Drift:** `+0.55 MB` (Virtually zero memory drift across repeated runs).
7. **Memory Reclaimed on LRU Eviction:** `207.7 MB` (Reclaimed when model slot is unloaded).
8. **Observed Peak Process-Tree RSS:** `787.3 MB` (Safety cushion of $> 2,200\text{ MB}$ under the 3,000 MB target).

---

## 3. Application Admission Guard Verification

- **Mechanism:** Implemented in [api_server.py](file:///d:/leaf-diseases-detector-main/api_server.py) (`lines 4934-4944`):
  ```python
  current_rss = gari_model_lifecycle.get_current_rss_mb()
  if current_rss > 2600.0:
      engine.lifecycle.check_and_unload_idle_models()
      gc.collect()
      if gari_model_lifecycle.get_current_rss_mb() > 2600.0:
          raise HTTPException(status_code=503, detail="Máy chủ AI hiện đang chịu tải bộ nhớ cao (>2,600 MB)...")
  ```
- **Test Execution:** Verified live in Scenario 02 (`02_memory_pressure_rejection.log`). When RSS $> 2,600.0\text{ MB}$, the system successfully attempted idle eviction and returned `HTTP 503 Service Unavailable`.
- **Status:** **PASS** (Application-level).

---

## 4. Operating System Hard Cap Deficit

- **Target Requirement:** Kernel-level hard limit that prevents the process tree from ever exceeding 3,000 MB physical RAM.
- **Current Technical Reality:** Neither `START_GARI.bat` nor `scripts/run_ai_worker.py` assigns the Python process to a Windows Job Object with `JOB_OBJECT_LIMIT_JOB_MEMORY`.
- **Status:** **HOLD (`HARD CAP NOT IMPLEMENTED`)**.
- **Sprint Commitment:** In strict compliance with audit rules, no Job Object was introduced during this evaluation sprint.

---

## 5. Final Evaluation Matrix

| Dimension | Evidence Reference | Test Method | Actual Result | Limitation | Status |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **Observed RAM** | `memory_audit_results.json` | Live process RSS tracking | Peak RSS $787.3\text{ MB}$, drift $+0.55\text{ MB}$ | Validated under single-request concurrency | **PASS** |
| **Admission Guard** | `02_memory_pressure_rejection.log` | Simulated elevated RSS | Returned HTTP 503 | Software-level only, dependent on Python runtime | **PASS** |
| **OS Hard Limit** | Windows OS Inspection | Job Object query | No Job Object bound | Kernel will not terminate process at 3GB | **HOLD** |
