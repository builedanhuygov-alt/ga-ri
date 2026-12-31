# GARI 3.0 — Production Readiness Assessment (`AUDIT/PRODUCTION_READINESS.md`)

## Subsystem Readiness Matrix

| Subsystem | Status | Notes |
|---|---|---|
| **Web API & Routing (`api_server.py`)** | Ready (Local) | `/health` and `/ready` now verify DB integrity, writable `uploads/`, `models/` presence, Redis status, and discovered AI model count. |
| **Authentication & Sessions** | Ready | Unified `/api/v1/auth/*` + `/api/auth/*` with HttpOnly `gari_session`, `SameSite=Lax`, double-submit `X-CSRF-Token`, Bcrypt hashing, and session revocation. |
| **Private Media Delivery** | Ready | Public `/uploads` static mount removed; gated by ownership check or HMAC-SHA256 signed URL (`gari_image_security.py`). |
| **AI Inference Lifecycle** | Ready (CPU) | Lazy loading, `max_cached=1`, `INFERENCE_SEMAPHORE`, RSS cap (`2800 MB`), idle auto-unload, real inference verified on 5 ConvNeXt models. |
| **Database Layer** | Ready (SQLite Local) | SQLite WAL + `foreign_keys=ON` + `gari_db_config.py` env isolation. PostgreSQL/PostGIS migration scripts exist under `tools/migrate_sqlite_to_postgres.py` (not run automatically). |
| **Containerization (`Dockerfile`)** | Partially Verified | `Dockerfile` and `docker-compose.yml` inspected and consistent; **Docker CLI is not installed on this Windows host**, so `docker build` could not be executed locally. |
| **External Cloud / DNS** | Not Modified | No cloud resources, DNS records, or production tunnels were altered. |
