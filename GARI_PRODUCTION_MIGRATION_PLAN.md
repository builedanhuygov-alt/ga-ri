# GARI — PRODUCTION MIGRATION & DEPLOYMENT PLAN

## 1. Executive Summary

This document details the production migration procedure for rolling out the **Crop Scope Gate** and **Safe Model Routing** architecture from the development branch `feature/crop-scope-gate` to the Gari production environment (`https://gari-team.vercel.app`).

The migration resolves critical agricultural classification risks (preventing silent fallback to `Model tong`, isolating Vietnamese black pepper from bell pepper, quarantining unsupported crops like durian and chili, and enforcing zero quota deduction on invalid inputs).

---

## 2. Staged Migration Roadmap

```
  [Stage 1: Local Verification] ────► [Stage 2: Staging / Preview PR] ────► [Stage 3: Preview Validation] ────► [Stage 4: Production Release]
       (COMPLETED - 15/15 PASS)             (Git Merge & CI Gate)               (Smoke Test Suite)                 (Zero-Downtime Rollout)
```

### Stage 1: Local Verification (COMPLETED)
- **Status**: PASSED (15/15 automated tests passed in `tests/test_crop_scope_gate.py`).
- **Branch**: `feature/crop-scope-gate`.
- **Changes**:
  - `gari_crop_registry.py` (Canonical crops, 8 states, taxonomy definitions).
  - `gari_inference_engine.py` (Crop Scope Gate, safe routing, bell pepper isolation).
  - `api_server.py` (API endpoint protection, zero-quota rules).
  - `frontend2/predict.html` (Mandatory crop selection dropdown).

### Stage 2: Pull Request & Code Review
1. Commit all verified changes to `feature/crop-scope-gate`.
2. Open a Pull Request targeting `main` (or active staging branch `preview/incident-recovery-2026-11-17`).
3. Run automated linting and static checks:
   - Verify zero hardcoded secrets or credentials.
   - Verify compatibility with Python 3.10+ and PyTorch CPU/CUDA.
4. Obtain engineering sign-off.

### Stage 3: Preview Deployment & Smoke Testing
1. Merge PR into staging branch.
2. Vercel automatically creates a Preview Deployment (e.g. `https://gari-team-preview.vercel.app`).
3. Connect preview edge proxy to a staging FastAPI backend instance running the new code.
4. Execute End-to-End Preview Smoke Test:
   - **Test 3.1**: Submitting without crop must yield `CROP_UNCONFIRMED` and 0 quota deducted.
   - **Test 3.2**: Submitting Durian or Chili must yield `UNSUPPORTED_CROP` and 0 quota deducted.
   - **Test 3.3**: Submitting Coffee with valid leaf must load `models/Coffee` and deduct 1 quota.
   - **Test 3.4**: Submitting "pepper" must route to `models/Black_Pepper`, never bell pepper.
   - **Test 3.5**: Frontend dropdown must block submission if no crop is selected.

### Stage 4: Production Rollout
1. Merge staging branch to `main`.
2. Deploy backend service with rolling reload (Gunicorn/Uvicorn workers reload sequentially).
3. Vercel auto-deploys frontend and edge proxy to `https://gari-team.vercel.app`.
4. Run live production health check (`GET /health` and `GET /api/plant/supported-crops`).

---

## 3. Pre-Deployment Checklist

Before merging and deploying to production, verify each item:

- [x] **No Retrained Checkpoints Required**: All weights (`models/Coffee`, `models/Black_Pepper`, `models/Rice`, `models/Tomato`, `models/Maize`, `models/Model tong`) remain unmodified.
- [x] **Zero Schema Breaking Changes**: The API contract maintains existing fields while adding structured metadata (`validation_state`, `canonical_crop`).
- [x] **Zero Quota Leakage**: Invariants confirmed that invalid images, unconfirmed crops, and unsupported crops cost 0 quota.
- [x] **Memory Limits Enforced**: `ModelLifecycleManager` maintains active memory <= 2800 MB RSS.
- [x] **Frontend Backward Compatibility**: Legacy clients sending `crop="auto"` are gracefully rejected with a helpful advisory message rather than crashing.
- [ ] **Environment Variables**: Verify `BACKEND_URL`, `HMAC_SECRET`, and `DATABASE_URL` are intact in Vercel Production Environment.

---

## 4. Zero-Downtime Deployment Strategy

To prevent interruption to ongoing diagnostic requests:
1. **Backend Deployment**:
   - The backend runs behind an ASGI application server (Uvicorn with Gunicorn process manager or systemd service).
   - Deployment utilizes `SIGHUP` or graceful worker reloads:
     ```bash
     # Example systemd / gunicorn graceful reload
     kill -HUP $(cat /run/gari/gari_backend.pid)
     ```
   - In-flight inference requests complete on existing worker processes while new requests are accepted by workers loading the new crop scope gate logic.
2. **Frontend & Edge Proxy Deployment**:
   - Vercel deployments are atomic by default. The preview URL is fully validated before production aliasing occurs.
   - Users transition seamlessly on next page load or API request.

---

## 5. Rollback Procedures

If an unexpected anomaly occurs during production release (e.g. unexpected model loading timeout or client API incompatibility):

### Immediate Action Plan:
1. **Frontend / Edge Rollback**:
   - In Vercel Dashboard -> Project `gari-team` -> Deployments.
   - Click the previous stable deployment (e.g., `dpl_9z7RZ1y1sRXZ7VTcEDdkUAQHQ2pL`) and select **Instant Rollback**.
   - Rollback propagation takes under 5 seconds globally.
2. **Backend Rollback**:
   - Revert git commit on the backend host:
     ```bash
     git checkout HEAD~1
     kill -HUP $(cat /run/gari/gari_backend.pid)
     ```
3. **Database Safeguard**:
   - Because this migration modifies zero database tables, rows, or schemas, rollback requires **no database restoration or data repair**.

---

## 6. Observability and Monitoring Rules

Configure log aggregation (Grafana / CloudWatch / Sentry) to monitor the following metrics:

1. `event=CROP_SCOPE_GATE_STOP`
   - Monitors frequency of rejected requests by reason (`crop_unconfirmed`, `unsupported_crop`, `unrecognized_crop`).
   - Alert threshold: If `crop_unconfirmed` exceeds 30% of total requests, frontend UX may require clearer user onboarding.
2. `event=CROP_MISMATCH_SUSPECTED`
   - Monitors cases where user selected a crop but leaf morphology strongly suggested another species.
3. `event=MODEL_LIFECYCLE`
   - Tracks model load times (must remain < 2500 ms) and memory eviction events.
4. `metric=quota_deducted`
   - Confirm that `quota_deducted == False` whenever `validation_state != "DIAGNOSIS_AVAILABLE"`.
