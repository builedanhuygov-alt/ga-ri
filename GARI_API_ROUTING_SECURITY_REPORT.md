# GARI — API ROUTING & GATEWAY SECURITY AUDIT REPORT

## 1. Executive Summary & Audited Surface

This security audit examines all HTTP endpoints in Gari that accept images for disease diagnosis:
1. `POST /api/plant/diagnose` (Primary web and mobile application diagnosis endpoint).
2. `POST /api/predict` (Backward compatibility endpoint).
3. `POST /predict` (Direct form submission endpoint).
4. `POST /api/v1/diagnose` (Enterprise B2B API-as-a-Service endpoint).

The audit verifies that frontend UI controls are backed by strict backend gateway enforcement, ensuring zero unauthorized model invocations and zero quota leakage across all ingress paths.

---

## 2. Security Assessment Matrix by Endpoint

| Security Control | `POST /api/plant/diagnose` | `POST /api/predict` & `/predict` | `POST /api/v1/diagnose` | Security Finding |
| :--- | :--- | :--- | :--- | :--- |
| **Authentication Enforcement** | Optional (Guest or Session token) | Optional (Guest or Session token) | **Mandatory** (`X-Gari-API-Key` or Bearer) | Verified. B2B strictly requires active org and API key. |
| **Crop Scope Gate** | Backend enforced via `resolve_canonical_crop` | Backend enforced via `resolve_canonical_crop` | Backend enforced via `resolve_canonical_crop` | Verified. Rejects empty/auto/invalid crops at gateway. |
| **Leaf Gate Enforcement** | Step 1 in `engine.predict()` | Step 1 in `engine.predict()` | Step 1 in `engine.predict()` | Verified. Non-leaf / blurry images halted before models. |
| **Specialist Availability Check** | Verified (`entry.weight_path.exists()`) | Verified (`entry.weight_path.exists()`) | Verified (`entry.weight_path.exists()`) | Verified. Missing weights yield `MODEL_UNAVAILABLE`. |
| **Zero-Quota Rejection** | `quota_deducted: False` | `quota_deducted: False` | `quota_deducted: False` | Verified. Database not incremented on rejections. |
| **Idempotency Protection** | RFC 9110 payload hash + token | RFC 9110 payload hash + token | Organization usage metering table | Verified. Replays return cached response without deduction. |
| **Concurrency & Queue Bounds** | Max queue depth: 16, Sem: 4 | Max queue depth: 16, Sem: 4 | Max queue depth: 16, Sem: 4 | Verified. HTTP 503 on queue saturation. |

---

## 3. Threat Modeling & Edge Case Replay

### Scenario 1: Request Without Crop Parameter (`crop=None` or `crop=""`)
- **Direct Curl Request**:
  ```bash
  curl -X POST http://localhost:8000/api/plant/diagnose -F "image=@sample.jpg"
  ```
- **Backend Behavior**:
  - `resolve_canonical_crop(None)` returns `None`.
  - Gateway returns HTTP 200 with JSON payload:
    ```json
    {
      "success": false,
      "status": "crop_unconfirmed",
      "validation_state": "CROP_UNCONFIRMED",
      "quota_deducted": false,
      "message": "Vui lòng chọn loại cây trồng trước khi chẩn đoán."
    }
    ```
- **Audit Verdict**: **PASS (No model invoked, 0 quota deducted)**.

### Scenario 2: Legacy Automatic Detection Bypass Attempt (`crop=auto`)
- **Request**: `crop="auto"`
- **Backend Behavior**:
  - `resolve_canonical_crop("auto")` explicitly evaluates `raw in ("auto", "detect", "all", ...)` and returns `None`.
  - Pipeline halts immediately. Model tong is never loaded.
- **Audit Verdict**: **PASS**.

### Scenario 3: Ambiguous English Keyword Injection (`crop="pepper"`)
- **Request**: `crop="pepper"`
- **Backend Behavior**:
  - `resolve_canonical_crop("pepper")` identifies `raw in AMBIGUOUS_CROP_ALIASES`.
  - Rejection logged: `Ambiguous crop alias 'pepper' rejected. Clarification required`.
  - Gateway returns `CROP_UNCONFIRMED` with 0 quota deducted.
- **Audit Verdict**: **PASS**.

### Scenario 4: Parameter Smuggling / Field Conflict
- **Request**: Form provides `crop="coffee"` and `crop_name="rice"`.
- **Backend Behavior**:
  - Evaluated via `target_crop = crop or crop_name or crop_id or crop_query`.
  - Primary field `crop` takes precedence (`"coffee"`).
  - Both fields are canonical; request routes deterministically to `models/Coffee`.
- **Audit Recommendation**: Add strict parameter congruence validation in future API versions to reject requests with contradictory crop parameters.

### Scenario 5: Direct API Call with Missing Model Checkpoint
- **Simulation**: Target model weights deleted or renamed.
- **Backend Behavior**:
  - Gateway checks `entry = engine.get_model_entry(target_model_dir)` and `entry.weight_path.exists()`.
  - Halts before inference, returning `validation_state: "MODEL_UNAVAILABLE"` and `quota_deducted: false`.
- **Audit Verdict**: **PASS (Graceful degradation, zero crash)**.

### Scenario 6: Concurrent / Duplicate Request Flooding (Replay Attack)
- **Simulation**: Rapid submission of identical image bytes and crop ID.
- **Backend Behavior**:
  - In-flight duplicate: HTTP 409 Conflict (*"Yêu cầu chẩn đoán cho hình ảnh này đang được xử lý..."*).
  - Completed duplicate: Returns cached JSON from SQLite idempotency store with `X-Idempotency-Status: HIT` and `idempotent_replay: true`.
  - Quota is deducted **only once**.
- **Audit Verdict**: **PASS**.

---

## 4. Ingress Security Invariant Summary

1. **No Client Trust**: The backend does NOT rely on frontend HTML/JS validation. Direct HTTP requests sent via `curl`, `Postman`, or automation scripts are subject to identical gateway validation.
2. **Deterministic Model Binding**: A request can only reach a model if its resolved `canonical_crop` explicitly matches that model's registered directory.
3. **Fail-Closed Principle**: Any unrecognized, ambiguous, or unconfirmed crop halts execution with 0 quota.
