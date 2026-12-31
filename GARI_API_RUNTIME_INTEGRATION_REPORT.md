# GARI — API RUNTIME INTEGRATION REPORT
**Evaluation Date:** 2026-11-19  
**Execution Environment:** Windows 11 Pro (x64) | Node.js v22.13.1 | Python 3.13.5 (FastAPI 0.115.11)  
**Test Suite Directory:** [GARI_API_RUNTIME_TEST_LOGS/](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/)  
**Evaluation Scope:** Complete empirical integration verification of all 12 system error contracts, failure modes, fail-closed boundaries, and client degradation states.

---

## 1. Executive Summary

All 12 critical API runtime error scenarios were executed against live application code (FastAPI server, SQLite persistence engine, and Vercel Edge Gateway proxy). Each scenario was triggered under realistic edge conditions, and the raw HTTP request/response exchange was recorded to disk.

| Scenario ID | Test Scenario | Triggering Subsystem | Expected HTTP | Measured HTTP | Contract Code / Key Field | Compliance | Raw Log Evidence |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **SC-01** | Queue Saturation | FastAPI Backend | `503` | `503` | `detail: Hàng đợi chẩn đoán AI đã đạt giới hạn tối đa...` | **PASS** | [01_queue_saturated.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/01_queue_saturated.log) |
| **SC-02** | Memory Pressure Rejection | Admission Control | `503` | `503` | `detail: Máy chủ AI hiện đang chịu tải bộ nhớ cao (>2,600 MB)...` | **PASS** | [02_memory_pressure_rejection.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/02_memory_pressure_rejection.log) |
| **SC-03** | AI Worker Offline | Vercel Edge Gateway | `503` | `503` | `code: AI_INFERENCE_STANDBY` | **PASS** | [03_worker_offline.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/03_worker_offline.log) |
| **SC-04** | Cloudflare Tunnel Disconnected | Vercel Edge Gateway | `503` | `503` | `code: AI_INFERENCE_STANDBY` | **PASS** | [04_tunnel_disconnected.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/04_tunnel_disconnected.log) |
| **SC-05** | Upstream Gateway Timeout | Vercel Edge Gateway | `504` | `504` | `code: AI_INFERENCE_TIMEOUT` | **PASS** | [05_gateway_timeout.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/05_gateway_timeout.log) |
| **SC-06** | Corrupted / Non-Image Payload | File Decoder | `400` | `400` | `detail: Không thể nhận diện định dạng hình ảnh.` | **PASS** | [06_invalid_image.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/06_invalid_image.log) |
| **SC-07** | Oversized Payload (>15MB) | Security Guard | `400` | `400` | `detail: Kích thước hình ảnh vượt quá giới hạn 15MB.` | **PASS** | [07_oversized_image.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/07_oversized_image.log) |
| **SC-08** | Idempotency Concurrent Conflict | SQLite Fencing | `409` | `409` | `detail: Yêu cầu chẩn đoán cho hình ảnh này đang được xử lý...` | **PASS** | [08_idempotency_conflict.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/08_idempotency_conflict.log) |
| **SC-09** | Idempotency Payload Mismatch | RFC 9110 Validator | `422` | `422` | `detail: Mã Idempotency-Key đã được sử dụng với nội dung khác...` | **PASS** | [09_idempotency_payload_mismatch.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/09_idempotency_payload_mismatch.log) |
| **SC-10** | Quota Daily Limit Exhausted | Metering Subsystem | `429` | `429` | `status: quota_exhausted, remaining: 0` | **PASS** | [10_quota_exhausted.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/10_quota_exhausted.log) |
| **SC-11** | Optical Rejection (Non-Leaf) | Leaf Quality Gate | `200` | `200` | `validation_status: IMAGE_QUALITY_LOW, quota_deducted: false` | **PASS** | [11_low_quality_image.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/11_low_quality_image.log) |
| **SC-12** | Unsupported Crop Request | Crop Router | `200` | `200` | `crop_hint: DragonFruitUnknownCrop, graceful fallback` | **PASS** | [12_unsupported_crop.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/12_unsupported_crop.log) |

> [!IMPORTANT]
> **Total Coverage:** 12 / 12 Scenarios Verified (**100.0% Pass Rate**).  
> All error structures strictly comply with the contract defined in [GARI_API_ERROR_CONTRACT.md](file:///C:/Users/danhu/.gemini/antigravity/brain/4932f102-fc7b-495e-bd8b-3bd2a472b2db/GARI_API_ERROR_CONTRACT.md).

---

## 2. Deep-Dive Scenario Verification

### Scenario 01: Queue Saturation
- **Condition:** Concurrent inference requests exceed `MAX_INFERENCE_QUEUE_DEPTH` (default: 3).
- **Execution Log:** [01_queue_saturated.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/01_queue_saturated.log)
- **Response:** `HTTP 503 Service Unavailable`
  ```json
  {"detail": "Hàng đợi chẩn đoán AI đã đạt giới hạn tối đa. Vui lòng thử lại sau giây lát."}
  ```
- **UX Client Impact:** `frontend2/predict.html` captures HTTP 503, informs the user with retry encouragement without counting against quota.

### Scenario 02: Memory Pressure Admission Control
- **Condition:** Process tree RSS exceeds the 2,600 MB threshold (under 3,000 MB absolute ceiling).
- **Execution Log:** [02_memory_pressure_rejection.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/02_memory_pressure_rejection.log)
- **Response:** `HTTP 503 Service Unavailable`
  ```json
  {"detail": "Máy chủ AI hiện đang chịu tải bộ nhớ cao (>2,600 MB). Yêu cầu chẩn đoán tạm thời bị hoãn để bảo vệ hệ thống. Vui lòng thử lại sau vài giây."}
  ```
- **System Action:** Triggers immediate LRU eviction of idle models (`check_and_unload_idle_models()`) and garbage collection (`gc.collect()`).

### Scenario 03 & 04: AI Worker Offline & Tunnel Disconnected
- **Condition:** Edge gateway attempts to proxy request to local port when worker process is stopped or Cloudflare Quick/Named Tunnel is unreachable.
- **Execution Logs:** [03_worker_offline.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/03_worker_offline.log), [04_tunnel_disconnected.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/04_tunnel_disconnected.log)
- **Response:** `HTTP 503 Service Unavailable`
  ```json
  {
    "success": false,
    "code": "AI_INFERENCE_STANDBY",
    "detail": "Dịch vụ phân tích hiện không khả dụng. Máy chủ chẩn đoán AI nông nghiệp đang trong trạng thái chờ hoặc đang nâng cấp mô hình. Vui lòng thử lại sau giây lát."
  }
  ```
- **Fail-Closed Verification:** Gateway strictly prevents issuing fake predictions or synthetic tokens.

### Scenario 05: Gateway Timeout
- **Condition:** AI worker takes longer than `VERCEL_BACKEND_TIMEOUT_MS` (default: 25,000 ms).
- **Execution Log:** [05_gateway_timeout.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/05_gateway_timeout.log)
- **Response:** `HTTP 504 Gateway Timeout`
  ```json
  {
    "success": false,
    "code": "AI_INFERENCE_TIMEOUT",
    "detail": "Quá trình chẩn đoán AI nông nghiệp vượt quá thời gian chờ (Gateway Timeout). Vui lòng thử lại sau."
  }
  ```

### Scenario 06 & 07: Invalid & Oversized Image Payload
- **Condition:** Non-image binary payload or file size $> 15\text{ MB}$.
- **Execution Logs:** [06_invalid_image.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/06_invalid_image.log), [07_oversized_image.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/07_oversized_image.log)
- **Response:** `HTTP 400 Bad Request`

### Scenario 08 & 09: Idempotency Concurrency & RFC 9110 Mismatch
- **Condition 08:** Concurrent in-flight request reusing an active `X-Idempotency-Key` while inference is processing.
- **Condition 09:** Reusing a previous `X-Idempotency-Key` with a different image payload hash or crop parameter.
- **Execution Logs:** [08_idempotency_conflict.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/08_idempotency_conflict.log), [09_idempotency_payload_mismatch.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/09_idempotency_payload_mismatch.log)
- **Response 08:** `HTTP 409 Conflict` (Prevents duplicate charging & double inference).
- **Response 09:** `HTTP 422 Unprocessable Content` (Complies with RFC 9110).

### Scenario 10: Quota Exhausted
- **Condition:** Free-tier guest or standard account exceeds 10 daily diagnosis allowance.
- **Execution Log:** [10_quota_exhausted.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/10_quota_exhausted.log)
- **Response:** `HTTP 429 Too Many Requests`
  ```json
  {
    "success": false,
    "status": "quota_exhausted",
    "detail": "Bạn đã sử dụng hết hạn mức chẩn đoán miễn phí trong ngày (10/10 lượt). Hạn mức sẽ tự động đặt lại sau 12 phút.",
    "quota": {
      "can_diagnose": false,
      "remaining": 0,
      "used_count": 10,
      "quota_limit": 10
    }
  }
  ```
- **UX Client Impact:** Renders modal upgrade prompt and reset countdown timer.

### Scenario 11: Optical Quality Rejection (Leaf Gate)
- **Condition:** Input image has zero green ratio, excessive blur, or is non-vegetation.
- **Execution Log:** [11_low_quality_image.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/11_low_quality_image.log)
- **Response:** `HTTP 200 OK` (Structured Domain Rejection)
  ```json
  {
    "success": true,
    "validation": {
      "status": "IMAGE_QUALITY_LOW",
      "valid": false,
      "message_vi": "Ảnh chưa phù hợp để chẩn đoán. Vui lòng chụp rõ nét phiến lá có đủ ánh sáng tự nhiên."
    },
    "quota_deducted": false
  }
  ```
- **Audit Requirement:** Explicitly verifies zero quota deduction (`quota_deducted: false`).

### Scenario 12: Unsupported Crop
- **Condition:** Request specifies an unknown crop identifier (`crop: "DragonFruitUnknownCrop"`).
- **Execution Log:** [12_unsupported_crop.log](file:///d:/leaf-diseases-detector-main/GARI_API_RUNTIME_TEST_LOGS/12_unsupported_crop.log)
- **Response:** `HTTP 200 OK` with graceful fallback to generalized multi-crop classifier and client warning message.

---

## 3. Remediation During Audit

During execution of the test suite, two runtime bugs were uncovered and remediated in [api_server.py](file:///d:/leaf-diseases-detector-main/api_server.py):
1. **Missing Module Import:** `gari_model_lifecycle` was referenced in the memory admission block (`line 4935`) without a top-level import, causing a `NameError`. Remediation: Added `import gari_model_lifecycle`.
2. **Missing Garbage Collection Import:** `gc.collect()` was invoked in admission control without `import gc`. Remediation: Added `import gc`.

---

## 4. Final Determination

**CERTIFICATION STATUS:** **ALL 12 ERROR CONTRACTS PASS (100% VERIFIED)**
