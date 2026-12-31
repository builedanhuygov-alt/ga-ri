# GARI — API ERROR CONTRACT & CLIENT/SERVER SPECIFICATION
**Document Version:** 1.0.0  
**Audit Date:** 2026-11-19  
**Specification Scope:** Comprehensive Error Handling Contract across Frontend Client (`frontend2/predict.html`), Proxy Gateway (`api/[...path].js`), and Authoritative Backend (`api_server.py`).

---

## 1. Architectural Overview & Design Principles

The Gari Agricultural Diagnosis API implements a robust, three-tier error contract:
1. **Authoritative Backend (`api_server.py`):** Enforces strict memory admission, queue depth limits, authentication, idempotency, and botanical leaf gating.
2. **Edge Proxy Gateway (`api/[...path].js`):** Intercepts network partitions, backend restarts, tunnel expirations, and timeouts, returning structured JSON under standard RFC 9110 status codes.
3. **Frontend Client (`frontend2/predict.html`):** Renders actionable agronomic guidance, user-friendly toast notifications, and safe retry mechanisms without crashing or displaying raw tracebacks.

```
[Client (Browser)] <=======> [Vercel Gateway: api/[...path].js] <=======> [AI Worker: api_server.py]
    predict.html                   Timeout (25s) / Conn Handler                  FastAPI + Engine
```

---

## 2. Canonical API Error Contract Matrix

| Failure Mode | Trigger Condition | Responsible Component | HTTP Status | Standard Error Code | Response Schema / Behavior |
| :--- | :--- | :--- | :-: | :--- | :--- |
| **Queue Saturation** | In-flight requests reach limit (`_INFERENCE_QUEUE_WAITERS >= 3`) | `api_server.py` | **503** | `QUEUE_SATURATED` | `{"detail": "Hàng đợi chẩn đoán AI đã đạt giới hạn tối đa. Vui lòng thử lại sau giây lát."}` |
| **Memory Pressure** | Process RSS exceeds 2,600 MB ceiling | `api_server.py` | **503** | `MEMORY_PRESSURE_ADMISSION_REJECTED` | `{"detail": "Máy chủ AI hiện đang chịu tải bộ nhớ cao (>2,600 MB). Yêu cầu chẩn đoán tạm thời bị hoãn..."}` |
| **Worker Offline** | FastAPI server stopped (`STOP_GARI.bat`), port 8000 closed | `api/[...path].js` | **503** | `AI_INFERENCE_STANDBY` | `{"success": false, "code": "AI_INFERENCE_STANDBY", "detail": "Hệ thống AI nông nghiệp hiện đang ở chế độ chờ..."}` |
| **Tunnel Disconnected** | Cloudflare Quick Tunnel terminated or DNS unreachable | `api/[...path].js` | **503** | `AI_INFERENCE_STANDBY` | `{"success": false, "code": "AI_INFERENCE_STANDBY", "detail": "Hệ thống AI nông nghiệp hiện đang ở chế độ chờ..."}` |
| **Gateway Timeout** | Total request processing exceeds 25,000 ms | `api/[...path].js` | **504** | `AI_INFERENCE_TIMEOUT` | `{"success": false, "code": "AI_INFERENCE_TIMEOUT", "detail": "Quá trình chẩn đoán AI nông nghiệp vượt quá thời gian chờ..."}` |
| **Empty / Missing Image** | No file uploaded, or file payload length = 0 bytes | `api_server.py` | **400** | `INVALID_IMAGE_PAYLOAD` | `{"detail": "Vui lòng tải lên file hình ảnh (field: 'image' hoặc 'file')."}` |
| **Oversized Image** | Uploaded file size exceeds 15 MB limit | `api_server.py` | **400** | `IMAGE_SIZE_EXCEEDED` | `{"detail": "Kích thước hình ảnh vượt quá giới hạn 15MB."}` |
| **Idempotency Conflict** | Duplicate request submitted while earlier request is in progress | `api_server.py` | **409** | `IDEMPOTENCY_IN_PROGRESS` | `{"detail": "Yêu cầu chẩn đoán cho hình ảnh này đang được xử lý trên máy chủ. Vui lòng không nhấn liên tục."}` |
| **Idempotency Payload Mismatch** | Same Idempotency-Key reused with different image hash or crop | `api_server.py` | **422** | `IDEMPOTENCY_PAYLOAD_MISMATCH` | `{"detail": "Mã Idempotency-Key đã được sử dụng với nội dung hình ảnh hoặc thông số chẩn đoán khác..."}` |
| **Quota Exhausted** | Guest or Registered user exceeds daily/plan diagnostic allowance | `api_server.py` | **429** | `QUOTA_EXHAUSTED` | `{"detail": "Bạn đã dùng hết lượt phân loại miễn phí.", "quota": {...}}` |
| **Non-Leaf / Blurry / Low Quality** | Input Gate rejects face, animal, tool, solid blue, or severe blur | `gari_inference_engine` | **200** | `REJECTED_LOW_QUALITY` | `{"status": "rejected_low_quality", "state": "REJECTED_LOW_QUALITY", "can_proceed_to_disease": false, "reason": "..."}` |
| **Unsupported Crop** | Auto mode identifies species outside 7 priority crops | `gari_inference_engine` | **200** | `UNSUPPORTED_CROP` | `{"status": "unsupported_crop", "state": "UNSUPPORTED_CROP", "can_proceed_to_disease": false, "prediction": "..."}` |

---

## 3. Detailed Payload Specifications

### 3.1 Failure Mode: Queue Saturation & Memory Admission (HTTP 503)
When the FastAPI AI Worker experiences resource constraints:
```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json; charset=utf-8
X-Request-Id: a7f8d91c4e20

{
  "detail": "Máy chủ AI hiện đang chịu tải bộ nhớ cao (>2,600 MB). Yêu cầu chẩn đoán tạm thời bị hoãn để bảo vệ hệ thống. Vui lòng thử lại sau vài giây."
}
```
**Frontend Client Behavior:**
- Catches HTTP 503.
- Displays non-blocking amber warning toast.
- Freezes diagnosis stage 1 with status message: *"Máy chủ AI hiện đang bận hoặc chịu tải cao. Vui lòng thử lại sau."*
- Enables the "Thử lại an toàn" (Safe Retry) button.

---

### 3.2 Failure Mode: AI Worker Offline or Tunnel Interrupted (HTTP 503)
When remote client attempts inference while Windows Worker is offline or Cloudflare tunnel dropped:
```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json; charset=utf-8
Access-Control-Allow-Origin: *

{
  "success": false,
  "code": "AI_INFERENCE_STANDBY",
  "detail": "Hệ thống AI nông nghiệp hiện đang ở chế độ chờ (On-Demand Standby) hoặc đang khởi động mô hình. Vui lòng thử lại sau giây lát."
}
```
**Frontend Client Behavior:**
- Distinguishes between permanent crashes and intentional on-demand standby.
- Prompts user: *"Máy chủ AI ở chế độ On-Demand Standby. Hãy khởi chạy START_GARI.bat trên máy trạm."*
- Strictly prevents misleading error popups such as *"Máy chủ phản hồi nội dung không hợp lệ hoặc đang bảo trì"*.

---

### 3.3 Failure Mode: Gateway Timeout (HTTP 504)
When upstream processing exceeds 25.0 seconds:
```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/json; charset=utf-8

{
  "success": false,
  "code": "AI_INFERENCE_TIMEOUT",
  "detail": "Quá trình chẩn đoán AI nông nghiệp vượt quá thời gian chờ (Gateway Timeout). Vui lòng thử lại sau."
}
```
**Frontend Client Behavior:**
- Sets Stage 3 (Analysis) to `timeout` state.
- Retains user-uploaded image in canvas; does not require re-selection.
- Unlocks the retry trigger with a fresh idempotent transaction.

---

### 3.4 Botanical Gate Rejection (HTTP 200 Structured Contract)
When the image fails leaf verification, the API deliberately returns HTTP 200 with an explicit rejection contract rather than a 4xx error. This allows frontend progress bars to complete Stage 1 honestly:
```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8

{
  "status": "rejected_low_quality",
  "state": "REJECTED_LOW_QUALITY",
  "can_proceed_to_disease": false,
  "selected_crop": null,
  "crop_id": null,
  "crop_name_vi": null,
  "confidence": 0.0,
  "reason": "Ảnh này không có lá cây phù hợp để chẩn đoán. Hãy tải ảnh chụp một chiếc lá.",
  "message": "Ảnh này không có lá cây phù hợp để chẩn đoán. Hãy tải ảnh chụp một chiếc lá.",
  "quality_metrics": {
    "width": 256.0,
    "height": 256.0,
    "mean_lum": 100.41,
    "color_std": 57.66,
    "lap_var": 1539.05,
    "green_ratio": 0.0,
    "yellow_ratio": 0.0,
    "brown_ratio": 0.0,
    "botanical_ratio": 0.0,
    "blue_ratio": 0.9355
  },
  "guidelines": [
    "Chụp gần một lá cây đơn lẻ rõ nét dưới ánh sáng ban ngày tự nhiên.",
    "Giữ chắc máy ảnh hoặc điện thoại để tránh rung nhòe (độ mờ LapVar phải đạt chuẩn).",
    "Đảm bảo vết bệnh nằm ở trung tâm khung hình."
  ]
}
```
**Frontend Client Behavior:**
- Stage 1: Marked as `failed` (*"Không đạt kiểm định: Ảnh không có lá cây phù hợp"*).
- Stage 2 (Crop ID): Marked as `skipped`.
- Stage 3 (Disease Analysis): Marked as `skipped`.
- Displays pedagogical guideline pills to assist the farmer with photo capture.

---

### 3.5 Unsupported Crop Out-of-Scope (HTTP 200 Structured Contract)
When Auto Mode detects a valid plant that is outside Gari's 7 priority commercial crops:
```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8

{
  "status": "unsupported_crop",
  "state": "UNSUPPORTED_CROP",
  "can_proceed_to_disease": false,
  "selected_crop": null,
  "crop_id": null,
  "prediction": "Cây trồng ngoài phạm vi ưu tiên",
  "reason": "Cây trồng ngoài phạm vi ưu tiên",
  "message": "Hệ thống hỗ trợ 7 nhóm cây trồng chủ lực: Cà phê, Tiêu, Lúa, Cà chua, Ngô, Ớt, Sầu riêng."
}
```
**Frontend Client Behavior:**
- Stage 1 (Leaf Gate): Marked as `completed` (Valid botanical leaf).
- Stage 2 (Crop Identification): Marked as `unsupported` (*"Cây trồng ngoài phạm vi ưu tiên"*).
- Stage 3 (Disease Analysis): Gracefully aborted.
- Suggests switching to Pro Mode or selecting a priority crop manually.

---

## 4. Contract Conformance Sign-Off

- **FastAPI Backend Compliance:** Verified in `api_server.py`.
- **Edge Gateway Compliance:** Verified in `api/[...path].js`.
- **Frontend State Integration:** Verified in `frontend2/predict.html`.
- **Audit Verdict:** The API error contract is unified, RFC 9110 compliant, fail-closed, and safe for production usage.
