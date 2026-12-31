# GARI 3.0 — Security Audit & Remediation (`AUDIT/SECURITY_AUDIT.md`)

## Findings & Verification Status

| ID | Category | Finding | Remediation Implemented | Status |
|---|---|---|---|---|
| **SEC-01** | XSS | Unescaped `innerHTML` in `frontend2/app.js` (Copilot bubbles, notifications, weather station, user profile) and `frontend2/predict.html` (assistant greeting & action cards). | Added `escapeHtml()` in `app.js` and `_escHtml()` in `predict.html`; switched user chat bubble to `textContent`. | **Fixed & Tested** |
| **SEC-02** | Auth & CSRF | `frontend2/auth-service-client.js` targeted `/api/v1/auth/*` and `/api/v1/auth/csrf` which were missing in `api_server.py`; auth pages also wrote `gari_token` to `localStorage`. | Added `/api/v1/auth/csrf`, `/api/v1/auth/register`, `/api/v1/auth/login`, `/api/v1/auth/logout`, `/api/v1/auth/me`, double-submit CSRF middleware, and removed `localStorage` bearer token writes. | **Fixed & Tested** |
| **SEC-03** | Dev Credentials | `database/seed_dev.py` had missing `import os`, hardcoded passwords (`Password123!`, `FarmerPassword123!`), and printed credentials to logs. | Fixed `import os`, replaced hardcoded passwords with `secrets.token_urlsafe(16)` (or env override), removed credential logging, retained `APP_ENV=production` fail-closed guard. | **Fixed** |
| **SEC-04** | Rate Limiting | `gari_auth.py` used an unlocked in-memory dict `_FAILED_ATTEMPTS`. | Added Redis-backed rate limiting when `REDIS_URL` is configured, with thread-safe `threading.Lock` in-memory fallback for single-instance local runs. | **Fixed & Tested** |
| **SEC-05** | Private Image Access | `api_server.py` mounted `/uploads` and `/api/uploads` as public `StaticFiles`; `gari_image_security.py` was empty (0 bytes). | Implemented `gari_image_security.py` (PIL decode/verify, 25MP decompression-bomb limit, dimension bounds, UUID filenames, path-traversal guard, HMAC-signed URLs) and replaced public static mounts with authenticated/signed `/uploads/{filename}` and `/api/uploads/{filename}` routes. | **Fixed & Tested** |
| **SEC-06** | Database Safety | SQLite WAL, foreign keys, busy timeout (`5000ms`), and environment isolation enforced in `gari_db_config.py`. | Verified isolation rules and integrity checks; no destructive migrations executed. | **Verified** |
| **SEC-07** | Configuration | `gari_config.py` fail-closes in production if `SESSION_SECRET`, `JWT_SECRET`, `GARI_GATEWAY_SECRET` are defaults/short, or if `DEBUG=1` or wildcard CORS is set. | Verified startup validation logic. | **Verified** |
