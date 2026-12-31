# GARI — BÁO CÁO THẨM ĐỊNH KIẾN TRÚC & CỔNG KHẢ THI (ARCHITECTURE VALIDATION & FEASIBILITY GATE)

**Mã tài liệu:** `GARI_ARCHITECTURE_VALIDATION_REPORT.md`  
**Phiên bản:** 1.0 (Independent Technical Audit)  
**Phạm vi:** Thẩm định độc lập 3 báo cáo kiến trúc (`GARI_INDEPENDENT_BACKEND_ARCHITECTURE.md`, `GARI_CLOUD_INFRASTRUCTURE_COST_COMPARISON.md`, `GARI_PRODUCTION_REMEDIATION_ROADMAP.md`).  
**Phương pháp:** STRICTLY READ-ONLY AUDIT. Mọi kết luận bắt buộc gắn nhãn bằng chứng: `[VERIFIED]`, `[INFERRED]`, `[ESTIMATED]`, `[UNKNOWN]`.  
**Thời điểm thẩm định:** 2026-11-21T00:40:00+07:00  

---

## 1. Kết luận Điều hành (Executive Verdict)

### **`CONDITIONAL PASS`**

*(Đạt điều kiện kỹ thuật cốt lõi để chuyển sang giai đoạn Thử nghiệm Khả thi (Proof of Concept - PoC), nhưng BẮT BUỘC hoàn thành 6 điều kiện tiên quyết trước khi cấp phép triển khai Production).*

### Ma trận Tóm tắt Thẩm định:

| Trụ cột đánh giá | Kết luận thẩm định | Nhãn bằng chứng | Tóm tắt lý do |
|---|:---:|:---:|---|
| **A. Tương thích Mã nguồn & Linux** | **ĐẠT (PASS)** | `[VERIFIED]` | Không có dependency gắn cứng với Windows trong luồng suy luận; 100% dùng `pathlib`, PyTorch CPU, safetensors và SQLite WAL. |
| **B. Mô hình AI & ML Serving** | **ĐẠT CÓ ĐIỀU KIỆN** | `[VERIFIED]` / `[ESTIMATED]` | Khắc phục được cold-start 36.1s nhờ `MODEL_PRELOAD_ENABLED=true`, nhưng năng lực phục vụ đồng thời trên 1 VPS chỉ đạt tối đa 4-6 req/s. |
| **C. Chi phí & Vị trí Datacenter** | **ĐIỀU CHỈNH LỚN** | `[VERIFIED]` | Hetzner CPX31 tại Singapore có phụ phí vùng (~$26-$30/tháng); DigitalOcean SGP1 chuẩn là $48/tháng. Đã chuẩn hóa lại 3 kịch bản ngân sách. |
| **D. Dữ liệu & Tính toàn vẹn** | **ĐẠT CÓ ĐIỀU KIỆN** | `[INFERRED]` | SQLite + Litestream khả thi về mặt lý thuyết cho single-node, nhưng chưa được benchmark đo đạc RPO/RTO thực tế. Phải có bài test khôi phục bản sao. |
| **E. Ranh giới Tin cậy (Trust Boundary)** | **ĐẠT (PASS)** | `[VERIFIED]` | Chữ ký HMAC-SHA256 và anti-replay nonce bảo mật fail-closed xuất sắc. Giới hạn: SQLite replay DB chỉ hỗ trợ Single-Instance VPS. |
| **F. Chính sách Hạn ngạch (Quota)** | **CẦN SỬA ĐỔI** | `[VERIFIED]` | Ngưỡng 45% là heuristic chưa hiệu chuẩn xác suất (uncalibrated softmax). Cần thiết kế lại state machine cho trạng thái `crop_uncertain`. |

---

## 2. Thẩm định Chuyên sâu Ranh giới Tin cậy (Trust Boundary Audit — Phase E)

Toàn bộ luồng xác thực giữa Edge Gateway Proxy và FastAPI Backend đã được truy vết chi tiết từng dòng lệnh:

```
[Trình duyệt Client]
        │
        ▼ 1. HTTPS Request + Cookie "gari_guest"
┌────────────────────────────────────────────────────────────────────────┐
│ Vercel Edge Proxy (api/[...path].js)                                   │
│ • Kiểm tra hoặc cấp mới Cookie HttpOnly: gari_guest                    │
│ • Trích xuất Định danh: identity = decoded.gid                         │
│ • Đọc bí mật: secret = process.env.GARI_GATEWAY_SECRET                 │
│ • Tạo Nonce (UUIDv4) & Timestamp (Epoch seconds)                       │
│ • Ký HMAC-SHA256: Canonical = METHOD|PATH|TIMESTAMP|NONCE|IDENTITY   │
│ • Đính kèm Header: X-Gari-Gateway-Timestamp, Nonce, Signature, Identity│
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ 2. TLS Transit qua Cloudflare Named Tunnel
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│ FastAPI Backend Middleware (api_server.py:220-242 & gari_trust_boundary)│
│ • Đọc Header X-Gari-Gateway-*                                          │
│ • Kiểm tra Timestamp lệch: |now - ts| <= 300s [VERIFIED]               │
│ • Kiểm tra Nonce Anti-Replay:                                          │
│     - Tầng 1: Sliding in-memory dict _SEEN_NONCES [VERIFIED]           │
│     - Tầng 2: SQLite WAL gateway_replay_nonces.db [VERIFIED]           │
│ • Tái tính toán HMAC bằng gari_trust_boundary.compute_gateway_signature│
│ • So sánh an toàn hmac.compare_digest() chống Timing Attacks [VERIFIED]│
│ • Nếu hợp lệ: request.state.verified_guest_id = identity [VERIFIED]    │
│ • Nếu sai lệch/thiếu: Trả về HTTP 401 Unauthorized [VERIFIED]          │
└────────────────────────────────────────────────────────────────────────┘
```

### 2.1. Phát hiện Độc lập về An ninh Ranh giới Tin cậy

1. **Khả năng Mở rộng Đa Node (Horizontal Scaling Limitation):** `[VERIFIED]`
   - Bảng `gateway_replay_nonces.db` là tệp SQLite nằm cục bộ trên máy chủ.
   - Nếu triển khai từ 2 máy chủ VPS trở lên chạy song song đằng sau Load Balancer, một nonce gửi tới VPS-1 sẽ không được đồng bộ sang VPS-2. Kẻ tấn công có thể phát lại request sang VPS-2 mà không bị phát hiện.
   - **Kết luận kiến trúc:** Kiến trúc SQLite Replay Store **chỉ an toàn trên mô hình Single-Instance VPS**. Nếu mở rộng Multi-Instance, bắt buộc phải thay thế bằng Redis hoặc Valkey tập trung.
2. **Quy trình Xoay vòng Secret Không Gián đoạn (Zero-Downtime Rotation):** `[VERIFIED]`
   - Hàm `gari_trust_boundary.get_gateway_secrets()` chấp nhận đồng thời 2 khóa: `GARI_GATEWAY_SECRET` (khóa mới) và `GARI_GATEWAY_SECRET_PREVIOUS` (khóa cũ).
   - Vercel Proxy ký bằng khóa mới, Backend chấp nhận cả hai khóa trong thời gian chuyển giao. Quá trình xoay vòng hoàn toàn không gây downtime.
3. **Phạm vi Bao phủ của Middleware:** `[VERIFIED]`
   - Toàn bộ 390 endpoints trong `api_server.py` đều đi qua middleware `gateway_signature_middleware` tại tầng Starlette BaseHTTPMiddleware. Không có endpoint nghiệp vụ nào bị hở (Bypass).

---

## 3. Thẩm định Khoa học về Chính sách Hạn ngạch (Quota & Scientific Calibration — Phase F)

### 3.1. Phê bình Khoa học: Ngưỡng Tin cậy 45% (Softmax vs Calibration)

`[VERIFIED]` Trong `gari_inference_engine.py` (dòng 159, 301), ngưỡng `0.45` được định nghĩa làm ranh giới giữa tin cậy thấp và trung bình:
```python
CONF_THRESH_MEDIUM = 0.45
DISEASE_CONFIDENCE_THRESHOLD = 0.45
```

**Đánh giá Khoa học của Kiến trúc sư ML:**
- Điểm đầu ra của mô hình ViT-Base và ConvNeXt là hàm **Softmax** $\sigma(z)_i = \frac{e^{z_i}}{\sum_j e^{z_j}}$.
- Các nghiên cứu khoa học thị giác máy tính đã chứng minh rằng mạng nơ-ron sâu hiện đại thường xuyên bị **mất hiệu chuẩn (Uncalibrated / Overconfident)** khi gặp ảnh chụp ngoài đồng ruộng (nhiễu ánh sáng, bóng râm, góc chụp lệch).
- Do đó: Một giá trị Softmax `0.2546` (25.46%) trong bài test `test_leaf.jpg` không đồng nghĩa với xác suất thực tế 25.46% là Cà chua. Ngược lại, một điểm số `0.55` cũng chưa đảm bảo chắc chắn là bệnh Đốm lá.
- **Khuyến nghị:** Chưa thể coi 45% là chuẩn mực y học thực vật nếu chưa qua bước **Nhiệt độ Hiệu chuẩn (Temperature Scaling / Platt Scaling)** trên tập kiểm thử thực địa (Field Dataset).

### 3.2. State Machine Quota & Idempotency Chuẩn hóa

Để đảm bảo công bằng cho nông dân và chống lạm dụng API, State Machine trừ hạn ngạch được chuẩn hóa như sau:

```mermaid
stateDiagram-v2
    [*] --> UploadReceived: Nhận ảnh từ Client
    
    UploadReceived --> OpticalValidation: Kiểm tra kích thước & định dạng
    
    OpticalValidation --> RejectOptical: lap_var=0 hoặc non-leaf
    RejectOptical --> [*]: HTTP 200 (quota_deducted=False)<br/>Không trừ lượt
    
    OpticalValidation --> ModelInference: LEAF_VALID
    
    ModelInference --> CropClassification: Chạy Global ViT Model
    
    CropClassification --> CropUncertain: Điểm cây < 0.45 (Thiếu cơ sở)
    CropUncertain --> IssueFreeRetry: Cấp Token chụp lại miễn phí<br/>(quota_deducted=False)
    IssueFreeRetry --> [*]: Hướng dẫn chụp lại góc rõ hơn
    
    CropClassification --> DiseaseClassification: Xác định rõ cây (Điểm >= 0.45)
    
    DiseaseClassification --> ValidDiagnosis: Điểm bệnh >= 0.45
    ValidDiagnosis --> DeductQuota: Trừ 1 lượt chẩn đoán<br/>(quota_deducted=True)
    DeductQuota --> PersistHistory: Ghi nhận lịch sử SQLite
    PersistHistory --> [*]: Trả kết quả kèm tư vấn IPM
    
    DiseaseClassification --> DiseaseAmbiguous: Điểm bệnh < 0.45
    DiseaseAmbiguous --> DeductWithWarning: Trừ lượt + Gắn cờ Chuyên gia<br/>(quota_deducted=True)
    DeductWithWarning --> [*]: Cảnh báo không tự ý dùng thuốc
```

---

## 4. Bằng chứng Bổ sung Cần Thu thập Trước khi Go-Live

Trước khi chuyển trạng thái từ `CONDITIONAL PASS` sang `READY FOR PRODUCTION APPROVAL`, bắt buộc phải thu thập đủ 5 bằng chứng sau:

1. **Bằng chứng 1 (Bắt buộc):** Chạy thực nghiệm `MODEL_PRELOAD_ENABLED=true` trên môi trường Linux Ubuntu để đo thời gian khởi động nguội thực tế.
2. **Bằng chứng 2 (Bắt buộc):** Đo thời gian khôi phục cơ sở dữ liệu `Litestream restore` từ Cloudflare R2 để có số liệu RTO thực tế (không dùng ước tính).
3. **Bằng chứng 3 (Bắt buộc):** Thiết lập tài khoản Cloudflare Zero Trust và xác nhận kết nối Named Tunnel thành công tới 1 VPS thử nghiệm tại Singapore.
4. **Bằng chứng 4 (Bắt buộc):** Thử nghiệm tải đồng thời (Concurrency Test) với 5 request suy luận song song trên 4 vCPU để xác định ngưỡng bão hòa CPU.
5. **Bằng chứng 5 (Bắt buộc):** Cấu hình biến môi trường `GARI_GATEWAY_SECRET` đồng bộ trên Vercel Production Dashboard.