# GARI 3.0 Architecture (`docs/GARI_3.0_ARCHITECTURE.md`)

## System Overview
GARI 3.0 is structured as a modular monolith built on **FastAPI** (`api_server.py`) with domain-isolated `gari_*.py` service modules, a lazy-loading **GARI Vision** inference lifecycle, and a vanilla ES-module frontend (`frontend2/`).

## Core Layers
1. **Security & Identity (`gari_auth.py`, `gari_config.py`, `gari_image_security.py`)**
   - Unified `/api/v1/auth/*` and `/api/auth/*` endpoints.
   - HttpOnly `gari_session` cookie + double-submit `gari_csrf_token` / `X-CSRF-Token` middleware.
   - Redis-backed login rate limiting (`REDIS_URL`) with thread-safe in-memory fallback.
   - Authenticated/HMAC-signed private image delivery (`/uploads/{filename}`, `/api/uploads/{filename}`) with decompression-bomb and path-traversal protection.
2. **Data Access (`gari_db_config.py`, `gari_database.py`)**
   - Environment-isolated SQLite with WAL mode, `foreign_keys = ON`, and `5000ms` busy timeout.
   - PostgreSQL migration path via `tools/migrate_sqlite_to_postgres.py`.
3. **GARI Vision 3.0 (`gari_inference_engine.py`, `gari_crop_registry.py`, `gari_model_lifecycle.py`, `gari_visual_localization.py`)**
   - Lazy model loading, `max_cached=1` LRU eviction, `2800 MB` RSS guard, bounded `INFERENCE_SEMAPHORE`, and Grad-CAM attention localization with agronomic disclaimers.
4. **GARI Intelligence 3.0 Foundation**
   - `gari_gis_service.py` & `gari_satellite_service.py` (Sentinel-1/2, NDVI/NDMI/EVI interfaces, farm boundaries).
   - `gari_weather_service.py` (weather & historical climate with source + timestamp).
   - `gari_risk_engine.py` (observed vs predicted risk separation).
   - `gari_knowledge.py`, `gari_digital_twin.py`, `gari_agent_orchestrator.py` (human-in-the-loop action confirmation).
