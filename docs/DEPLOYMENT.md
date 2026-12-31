# GARI 3.0 Deployment Guide (`docs/DEPLOYMENT.md`)

## Container & Compose Configuration
- `Dockerfile`: `python:3.11-slim`, non-root user `gari` (UID 1000), installs `requirements-production.txt`, exposes port `8000`, `HEALTHCHECK` against `/health`.
- `docker-compose.yml`: Runs `gari-backend` (`APP_ENV=production`, `MAX_CACHED_MODELS=3`, `12G` memory limit, `3.5` CPU limit) behind `nginx:1.25-alpine`.

## Required Production Environment Variables
- `APP_ENV=production`
- `SESSION_SECRET` (>= 32 random characters)
- `JWT_SECRET` (>= 32 random characters)
- `GARI_GATEWAY_SECRET` (>= 32 random characters)
- `ALLOWED_ORIGINS` (explicit comma-separated HTTPS origins; `*` is rejected at startup)
- Optional: `REDIS_URL` for multi-worker rate limiting.

## Local Validation Limitation
- Docker is not installed on the current Windows development host, so `docker build` was not executed locally. Configuration files (`Dockerfile`, `docker-compose.yml`, `gari_config.py`) were audited and validated via unit tests.
