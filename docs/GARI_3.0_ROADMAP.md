# GARI 3.0 Roadmap (`docs/GARI_3.0_ROADMAP.md`)

## Completed in GARI 3.0 Hardening (`gari-3.0-hardening`)
- P0 Security remediation (XSS escaping, CSRF double-submit, HttpOnly cookie auth unification, private image delivery, dev seed hardening, Redis-capable rate limiting).
- AI inference bugfix (`NameError` in `gari_inference_engine.py`), registry deduplication, SHA-256 inventory & evaluation CLI (`tools/evaluate_models.py`).
- Subsystem-aware `/health` and `/ready` probes.
- Dashboard KPI wiring to real backend endpoints (`/api/dashboard/stats`, `/api/models`).

## Next Milestones
1. **Independent Field Dataset Validation**: Collect held-out labeled field images per crop and run `tools/evaluate_models.py --dataset` to promote `Available` models to `Production-approved`.
2. **PostgreSQL + PostGIS Cutover**: Execute `tools/migrate_sqlite_to_postgres.py` in staging with Redis enabled for multi-worker horizontal scaling.
3. **Live Satellite & Weather Connectors**: Bind Sentinel Hub / Open-Meteo credentials in staging for automated `gari_satellite_service` and `gari_weather_service` ingestion.
4. **Container Build & CI Gate**: Run `docker build` and `tests/test_gari_3_0_hardening.py` in GitHub Actions on every PR.
