# GARI 3.0 — Automated Test & Verification Report (`AUDIT/TEST_REPORT.md`)

## Environment
- **OS:** Windows (`win32`)
- **Python:** `3.14.0` (`C:\Python314\python.exe`)
- **Hardware:** ~16 GB RAM (`16,869,343,232` bytes), CPU-only (`torch 2.9.1+cpu`, `cuda=False`)
- **Branch:** `gari-3.0-hardening`

## 1. Backend, Security & Isolation Tests
- **Command:** `python -m pytest tests/test_gari_3_0_hardening.py tests/test_quota_atomic_consume.py -v --tb=short`
- **Result:** **10 passed, 0 failed** (14.12s)
- **Covered:**
  - `/api/health` and `/api/ready` subsystem checks (`database`, `uploads_storage`, `models_storage`, `ai_registered_models`)
  - `/api/models` registry deduplication
  - `/api/v1/auth/csrf`, `/api/v1/auth/register`, `/api/v1/auth/me`, CSRF double-submit enforcement (`403` without `X-CSRF-Token`, `200` with token), `/api/v1/auth/logout` session revocation (`401` after logout)
  - Login rate limiting (`429` after 5 failed attempts)
  - Private image access (`/uploads/{file}`, `/api/uploads/{file}` -> `401` unauthenticated, `403` non-owner, `200` signed URL, `401` tampered signature, path traversal blocked)
  - Malformed upload validation (empty, non-image, SVG/XSS payload, undersized `10x10` image)
  - Farm IDOR isolation (User B cannot list or delete User A's farm)
  - Frontend static checks (no `localStorage` bearer token writes, `escapeHtml` exported and used)
  - Atomic quota consumption (`tests/test_quota_atomic_consume.py`)

## 2. AI Crop-Scope Gate & Real Model Inference Tests
- **Command:** `python -m pytest tests/test_crop_scope_gate.py -v --tb=short`
- **Result:** **35 passed, 0 failed** (23.88s) — after fixing `NameError: name 'model_dir_name' is not defined` in `gari_inference_engine.py`.
- **Sample Real-Weight Benchmark (`tools/evaluate_models.py --benchmark-sample tests/fixtures/test_leaf.jpg --models Coffee,Tomato,Rice,Black_Pepper,Maize --limit 5`):**
  - All 5 models (`Black_Pepper`, `Coffee`, `Maize`, `Rice`, `Tomato`) loaded, ran real forward pass + Grad-CAM, and unloaded cleanly within ~723–788 MB RSS.

## 3. Live Server & Playwright Responsive Verification
- **Server:** `python -m uvicorn api_server:app --host 127.0.0.1 --port 8000`
- **HTTP 200 Verified:** `/health`, `/ready`, `/`, `/login`, `/register`, `/predict`, `/farms`, `/docs`, `/api/models`.
- **Playwright (Chromium Headless):** 4 viewports (`1440x900`, `1366x768`, `768x1024`, `390x844`) × 5 pages (`/`, `/predict`, `/login`, `/register`, `/farms`) = **20/20 checks passed with `overflow=False` and `page_errors=0`**.
- **Screenshots:** `tests/screenshots/gari3_index_desktop_1440.png`, `tests/screenshots/gari3_index_mobile_390.png`, `tests/screenshots/gari3_predict_desktop_1440.png`, `tests/screenshots/gari3_predict_mobile_390.png`.

## 4. Known Limitations / Skipped Suites
- `tests/test_memory_optimization.py` (8 fixture errors) and `tests/test_phase_3_5h_7_isolation.py` (3 pre-existing failures due to hardcoded production DB hash & missing preview tables) were observed in the initial baseline run and left outside the hardening diff.
- `docker build` was not executed because Docker is not installed on this Windows host.
