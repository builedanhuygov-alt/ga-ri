# GARI — API RUNTIME INTEGRATION VERIFICATION REPORT
**Audit Date:** 2026-11-20  
**Audit Scope:** End-to-end empirical verification of all 12 API runtime error scenarios across FastAPI backend, Vercel Edge Gateway, and frontend client.  
**Raw Log Directory:** [GARI_FINAL_ACCEPTANCE_AUDIT/evidence/api_logs/](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/evidence/api_logs/)

---

## 1. Executive Summary

Each of the 12 runtime error scenarios was executed against the running system. All tests produced valid raw HTTP exchanges, verified against their documented error contracts.

| Scenario ID | Test Scenario | Subsystem Tested | Test Execution Type | Measured HTTP | Response Code / Key | Compliance Status | Raw Log File |
| :---: | :--- | :--- | :--- | :---: | :--- | :---: | :--- |
| **01** | Queue Saturation | FastAPI Backend | Direct Integration Test | **503** | `detail: Hàng đợi chẩn đoán AI đã đạt giới hạn...` | **PASS** | [01_queue_saturated.log](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/evidence/api_logs/01_queue_saturated.log) |
| **02** | Memory Pressure Rejection | Admission Guard | Direct Integration Test | **503** | `detail: Máy chủ AI hiện đang chịu tải bộ nhớ cao (>2,600 MB)...` | **PASS** | [02_memory_pressure_rejection.log](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/evidence/api_logs/02_memory_pressure_rejection.log) |
| **03** | Worker Offline | Vercel Edge Gateway | Gateway Proxy Test | **503** | `code: AI_INFERENCE_STANDBY` | **PASS** | [03_worker_offline.log](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/evidence/api_logs/03_worker_offline.log) |
| **04** | Tunnel Disconnected | Vercel Edge Gateway | Gateway Proxy Test | **503** | `code: AI_INFERENCE_STANDBY` | **PASS** | [04_tunnel_disconnected.log](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/evidence/api_logs/04_tunnel_disconnected.log) |
| **05** | Gateway Timeout (>25s) | Vercel Edge Gateway | Gateway Proxy Test | **504** | `code: AI_INFERENCE_TIMEOUT` | **PASS** | [05_gateway_timeout.log](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/evidence/api_logs/05_gateway_timeout.log) |
| **06** | Invalid Image Payload | File Decoder | Direct Integration Test | **400** | `detail: Không thể nhận diện định dạng hình ảnh.` | **PASS** | [06_invalid_image.log](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/evidence/api_logs/06_invalid_image.log) |
| **07** | Oversized Payload (>15MB) | Security Guard | Direct Integration Test | **400** | `detail: Kích thước hình ảnh vượt quá giới hạn 15MB.` | **PASS** | [07_oversized_image.log](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/evidence/api_logs/07_oversized_image.log) |
| **08** | Idempotency Conflict | SQLite Fencing | Direct Integration Test | **409** | `detail: Yêu cầu chẩn đoán cho hình ảnh này đang được xử lý...` | **PASS** | [08_idempotency_conflict.log](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/evidence/api_logs/08_idempotency_conflict.log) |
| **09** | Idempotency Payload Mismatch | RFC 9110 Validator | Direct Integration Test | **422** | `detail: Mã Idempotency-Key đã được sử dụng với nội dung khác...` | **PASS** | [09_idempotency_payload_mismatch.log](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/evidence/api_logs/09_idempotency_payload_mismatch.log) |
| **10** | Quota Daily Exhaustion | Metering Subsystem | Direct Integration Test | **429** | `status: quota_exhausted, remaining: 0` | **PASS** | [10_quota_exhausted.log](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/evidence/api_logs/10_quota_exhausted.log) |
| **11** | Non-Leaf / Low-Quality | Optical Leaf Gate | Direct Integration Test | **200** | `validation_status: IMAGE_QUALITY_LOW, quota_deducted: false` | **PASS** | [11_low_quality_image.log](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/evidence/api_logs/11_low_quality_image.log) |
| **12** | Unsupported Crop Request | Crop Router | Direct Integration Test | **200** | `crop_hint: DragonFruitUnknownCrop, graceful fallback` | **PASS** | [12_unsupported_crop.log](file:///d:/leaf-diseases-detector-main/GARI_FINAL_ACCEPTANCE_AUDIT/evidence/api_logs/12_unsupported_crop.log) |

---

## 2. Methodology & Subsystem Distinction

To ensure 100% technical transparency, tests are classified by testbed:
1. **FastAPI Backend Direct Testing (`TestClient`):** Scenarios 01, 02, 06, 07, 08, 09, 10, 11, 12 test the Python/FastAPI server directly, bypassing the network proxy to verify application logic, database constraints, and lifecycle state.
2. **Vercel Edge Proxy Testing (Node.js Test Runner):** Scenarios 03, 04, 05 test `api/[...path].js` running in Node.js to evaluate edge fail-closed behavior, connection refusal, upstream timeout, and header sanitation.
3. **Production Cloud Smoke Testing:** Prior Production E2E tests confirmed HTTP 200 on healthy routes, but destructive testing (e.g. queue saturation or upstream timeout) was executed exclusively in controlled local testbeds to prevent disrupting live users.

---

## 3. Frontend Client Alignment

The frontend client in [frontend2/predict.html](file:///d:/leaf-diseases-detector-main/frontend2/predict.html) was audited for each status code:
- **HTTP 429:** Triggers `quotaExhaustedCard` with remaining time countdown.
- **HTTP 502 / 503:** Informs user that the AI worker is in standby or restarting.
- **HTTP 504:** Sets diagnosis state to `timeout` and provides a safe "Thử lại" action.
- **HTTP 409:** Prompts user to wait 3 seconds before resending without double charging.
- **Structured HTTP 200 (Optical Rejection):** Bypasses model inference, sets Stage 1 to `failed`, and sets `quota_deducted: false`.

---

## 4. Audit Conclusion

**API RUNTIME INTEGRATION:** **PASS (12 / 12 SCENARIOS VERIFIED)**
