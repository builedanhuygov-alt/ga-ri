# GARI — BÁO CÁO ĐÁNH GIÁ ĐIỀU KIỆN PHÁT HÀNH PRODUCTION (READ-ONLY)

**Thời điểm đánh giá:** 2026-11-21T00:25:00+07:00  
**Vai trò:** Independent Principal Systems Architect & Security Reviewer  
**Phạm vi:** Đánh giá độc lập, thuần đọc (Read-Only). Tuyệt đối không can thiệp mã nguồn, không thay đổi cấu hình, không deploy.  
**Tham chiếu nguồn:**
- `GARI_AUTONOMOUS_PREVIEW_DEPLOYMENT_REPORT.md` (Báo cáo triển khai Preview)
- `GARI_PREVIEW_DEPLOYMENT_RESULT.md` (Báo cáo kết quả Preflight)
- `GARI_INCIDENT_RELEASE_MANIFEST.md`
- Trạng thái trực tiếp: Vercel Preview (`https://gari-team-fnrxgfcsv-bui11.vercel.app`), Vercel Production (`https://gari-team.vercel.app`), Cloudflare Quick Tunnel (`https://litigation-kent-fought-yarn.trycloudflare.com`).

---

## 1. Kiểm tra Kiến trúc Toàn diện (Production Architecture Analysis)

Hệ thống Gari hiện tại có kiến trúc lai (Hybrid Split-Tier) phân tán giữa đám mây và máy trạm cục bộ:

```
[ Người dùng / Trình duyệt ]
             │
             ▼ (HTTPS)
┌────────────────────────────────────────────────────────┐
│             Vercel Cloud (Singapore sin1)              │
│  ├─ Static Frontend (HTML5/CSS3/Vanilla JS)            │
│  ├─ Auth Server (Python / api/index.py) ──> Neon DB    │
│  └─ Edge Gateway Proxy (Node.js / api/[...path].js)    │
└──────────────────────────┬─────────────────────────────┘
                           │ (Server-to-Server HMAC-SHA256)
                           │ (Internet via Cloudflare Quick Tunnel)
                           ▼
┌────────────────────────────────────────────────────────┐
│     Máy trạm cục bộ (Windows Workstation / Laptop)     │
│  ├─ Cloudflare Quick Tunnel Daemon (cloudflared.exe)   │
│  ├─ FastAPI AI Backend (api_server.py :8000)           │
│  ├─ 51 Mô hình AI (ViT-Base, ConvNeXt, ONNX / PyTorch) │
│  ├─ Quota & History Database (SQLite: disease_detector.db)
│  └─ Anti-Replay Nonce Store (SQLite: gateway_replay_nonces.db)
└────────────────────────────────────────────────────────┘
```

### 1.1. Phân định thành phần Độc lập vs Phụ thuộc Máy trạm

| Thành phần | Môi trường Hosting | Tính độc lập | Rủi ro vận hành |
|---|---|:---:|---|
| **Web Frontend UI** | Vercel Edge CDN | **Độc lập 100%** | Sẵn sàng toàn cầu, có caching và SSL tự động. |
| **Auth Server (`api/index.py`)** | Vercel Serverless Functions | **Độc lập 100%** | Chạy trên đám mây Vercel, kết nối cơ sở dữ liệu Neon PostgreSQL qua `DATABASE_URL`. |
| **Edge Gateway Proxy (`api/[...path].js`)** | Vercel Serverless Functions | **Độc lập** | Thực hiện ký HMAC-SHA256 và chuyển tiếp yêu cầu đến backend. |
| **FastAPI Backend (`api_server.py`)** | **Máy trạm Windows (Localhost)** | **PHỤ THUỘC 100%** | Chạy cục bộ trên port 8000 của máy tính cá nhân. Nếu máy tắt, sleep, mất điện hoặc ngắt mạng, toàn bộ API chẩn đoán và quota ngừng hoạt động. |
| **Cloudflare Quick Tunnel** | **Máy trạm Windows (Process)** | **PHỤ THUỘC 100%** | Sử dụng chế độ Quick Tunnel tạm thời (`trycloudflare.com`). Không có SLA, tự động thay đổi URL sau mỗi lần khởi động lại. |
| **Kho Mô hình AI (51 Models)** | **Ổ cứng máy trạm (`models/`)** | **PHỤ THUỘC 100%** | Trọng số PyTorch (ViT-Base 327MB) lưu trữ cục bộ, suy luận bằng CPU máy trạm. |
| **Cơ sở dữ liệu Quota & Chẩn đoán** | **SQLite cục bộ (`database/disease_detector.db`)** | **PHỤ THUỘC 100%** | Ghi trực tiếp vào file SQLite trên ổ D:, không có cơ chế replication hoặc backup đám mây tự động. |
| **Anti-Replay Nonce Store** | **SQLite cục bộ (`database/gateway_replay_nonces.db`)** | **PHỤ THUỘC 100%** | Lưu trên ổ cứng cục bộ, dùng chế độ WAL. |

> [!WARNING]
> **KẾT LUẬN KIẾN TRÚC:**
> Hiện tại, Gari **chưa phải là một hệ thống SaaS đám mây độc lập hoàn chỉnh**. Lớp tính toán cốt lõi (Core AI Inference, Business Logic Quota, Replay Protection Store) vẫn phụ thuộc tuyệt đối vào máy trạm cá nhân đang chạy ngầm thông qua Cloudflare Quick Tunnel.

---

## 2. Đánh giá Độ ổn định & Năng lực Vận hành (Reliability Review)

### 2.1. Vấn đề Xoay vòng URL Tunnel (Tunnel URL Rotation)
- **Hiện trạng:** Script `start_gari_on_demand.ps1` tạo Cloudflare Quick Tunnel thông qua lệnh:
  `cloudflared.exe tunnel --url http://127.0.0.1:8000`
- **Hệ quả:** Mỗi lần khởi động lại máy hoặc chạy lại script, Cloudflare cấp một tên miền ngẫu nhiên mới (ví dụ: `https://litigation-kent-fought-yarn.trycloudflare.com`).
- **Rủi ro Production:** Nếu phát hành lên Production, biến `VERCEL_BACKEND_API_URL` của môi trường Production phải được cập nhật thủ công mỗi lần máy trạm khởi động lại. Nếu không cập nhật kịp thời, toàn bộ người dùng Production sẽ gặp lỗi `HTTP 503 Gateway Unavailable`.

### 2.2. Trễ khởi động nguội Mô hình AI & Nguy cơ Timeout (Cold-Start Latency & 504 Timeout)
- **Bằng chứng thực nghiệm:** Trong quá trình smoke test, lần chẩn đoán đầu tiên đã kích hoạt quá trình nạp mô hình ViT-Base (`Model tong`, 327.43 MB) lên CPU.
- **Thời gian nạp thực tế ghi nhận:** **`36,146.5 ms` (~36.1 giây)**.
- **Hệ quả trực tiếp:** Vercel Edge Proxy và client đã timeout ở mốc 15–20 giây, trả về lỗi:
  ```json
  {"success": false, "code": "AI_INFERENCE_TIMEOUT", "detail": "Quá trình chẩn đoán AI nông nghiệp vượt quá thời gian chờ (Gateway Timeout)."}
  ```
- Sau khi mô hình đã nằm trong RAM (`761 MB`), các lần suy luận tiếp theo đạt tốc độ ổn định `339.81 ms`.
- **Rủi ro:** Khi worker bị restart hoặc mô hình bị dỡ khỏi bộ nhớ (cơ chế `MODEL_IDLE_TIMEOUT_SECONDS=120`), người dùng tiếp theo chắc chắn sẽ bị timeout 504 ở lần gửi ảnh đầu tiên.

### 2.3. Khả năng Chịu tải Đồng thời (Concurrency Bottleneck)
- **Cấu hình hiện tại:**
  - `MAX_CONCURRENT_INFERENCES = 1`
  - `MAX_INFERENCE_QUEUE_DEPTH = 3`
  - Phần cứng suy luận: CPU (không có GPU dedicated).
- **Đánh giá:** Hệ thống chỉ có thể phục vụ 1 yêu cầu suy luận tại một thời điểm, hàng đợi tối đa 3 yêu cầu. Nếu có trên 4 người dùng đồng thời bấm chẩn đoán, các yêu cầu sau sẽ bị từ chối ngay lập tức với lỗi `429 Too Many Requests` hoặc `503 Server Busy`. Không thể đáp ứng tải thực tế của Production nếu có chiến dịch truyền thông hoặc lượng người dùng tăng đột biến.

### 2.4. Tính Bền vững & Sao lưu Dữ liệu (Database Persistence & Backup)
- File SQLite `disease_detector.db` lưu trữ toàn bộ lịch sử chẩn đoán của nông dân và hạn ngạch.
- Cơ chế ghi file cục bộ không hỗ trợ multi-region failover. Nếu ổ cứng gặp sự cố, dữ liệu người dùng sẽ bị mất nếu không có quy trình backup định kỳ lên cloud storage (S3/R2).

---

## 3. Đánh giá Chuyên sâu Chức năng AI Diagnosis (AI Diagnosis Assessment)

### 3.1. Phân tích Kết quả Thử nghiệm trên Preview

Chi tiết phản hồi từ bài test thực tế:
- **Tệp thử nghiệm:** `tests/fixtures/test_leaf.jpg` (Fixture nội bộ, kích thước 256x256, độ sáng đạt chuẩn, tỷ lệ thực vật 100%).
- **Cây trồng nhận diện:** `Cà chua` (Tomato).
- **Điểm tin cậy (Confidence Score):** **`25.46%` (`0.2546`)** — Dưới ngưỡng tin cậy an toàn (`45%`).
- **Trạng thái phân loại:** **`crop_uncertain`** (Chưa đủ cơ sở xác định cây trồng).
- **Hành vi Hạn ngạch:** **`quota_deducted: true`** (Hạn ngạch của khách bị trừ từ `5/5` xuống `4/5`).

### 3.2. Những gì Pipeline ĐÃ CHỨNG MINH ĐƯỢC
1. Toàn bộ luồng dữ liệu (Data Pipeline) từ Client $\rightarrow$ Vercel Edge Proxy (Ký HMAC) $\rightarrow$ Cloudflare Tunnel $\rightarrow$ FastAPI Backend $\rightarrow$ Tiền xử lý ảnh $\rightarrow$ Bộ lọc quang học (Botanical Leaf Gate) $\rightarrow$ Nạp mô hình PyTorch $\rightarrow$ Trích xuất dự đoán $\rightarrow$ Tạo cấu trúc JSON trả lời $\rightarrow$ Đồng bộ cơ sở dữ liệu đã vận hành **hoàn toàn chính xác về mặt kỹ thuật**.
2. Bộ lọc ảnh quang học hoạt động xuất sắc: Đã phát hiện và từ chối ảnh giả mạo/chất lượng thấp (`scratch/test_leaf_sample.jpg` có lap_var=0) mà **không trừ hạn ngạch** của người dùng.
3. Nguyên tắc an toàn nông nghiệp (Safety Guardrails): Khi độ tin cậy thấp, hệ thống chủ động đưa ra trạng thái `crop_uncertain`, không phán đoán bừa bãi và từ chối hướng dẫn dùng thuốc bảo vệ thực vật.
4. Cách trình bày kết quả: Hệ thống hiển thị rõ ràng là "Độ tin cậy" (Confidence), không đánh tráo khái niệm thành "Độ chính xác" (Accuracy).

### 3.3. Lỗ hổng Chính sách Sản phẩm (Product Policy Issue): Trừ Hạn ngạch khi Cây trồng Chưa chắc chắn
- **Vấn đề phát hiện:** Khi ảnh vượt qua bộ lọc lá (`LEAF_VALID`), nhưng mô hình AI toàn cục không nhận diện được loại cây trồng (`confidence = 25.46%`, trạng thái `crop_uncertain`), hệ thống **vẫn trừ 1 lượt chẩn đoán** của người dùng (`quota_deducted: true`).
- **Hệ quả trải nghiệm:** Nông dân gửi ảnh thật nhưng nhận được thông báo *"Chưa đủ cơ sở xác định cây trồng, vui lòng thử lại"* và bị mất luôn 1 lượt trong tổng số 5 lượt miễn phí mỗi ngày.
- **Khuyến nghị chính sách:** Đối với trạng thái `crop_uncertain`, hệ thống nên cho phép người dùng một cơ chế chụp lại miễn phí (Free Retry Token) hoặc chỉ trừ hạn ngạch khi đã xác định được cây trồng và bệnh hại có độ tin cậy $\ge 45\%$.

### 3.4. Khoảng cách Thực địa (Field Readiness Gap)
- Thử nghiệm thành công dựa trên **fixture tiêu chuẩn** (`test_leaf.jpg`), chưa thể chứng minh độ chính xác trên ảnh thực tế tại ruộng (ảnh ngoài đồng có bóng râm, sâu bệnh phức tạp, ánh sáng ngược, vết bẩn, góc chụp méo mó). Chưa đủ dữ liệu thực địa để tự tin công bố khả năng chẩn đoán chính xác 100% ngoài sản xuất.

---

## 4. Đánh giá An ninh & Ranh giới Tin cậy (Security Review)

### 4.1. Điểm mạnh Đã Xác nhận (Security Strengths Verified)
1. **Xác thực Gateway HMAC-SHA256:**
   - Cơ chế ký kết nối giữa Vercel Edge và Backend liên kết chặt chẽ HTTP Method, Path chuẩn hóa, Timestamp, Nonce và Định danh người dùng.
   - 100% các request giả mạo, sai chữ ký, sửa đổi path, sửa đổi định danh đều bị chặn đứng với mã `HTTP 401 Unauthorized`.
2. **Chống tấn công phát lại (Anti-Replay Protection):**
   - Cơ chế 2 tầng: Bộ nhớ đệm Memory + Bảng SQLite Persistent (`gateway_replay_nonces.db` WAL mode).
   - Thử nghiệm gửi lại chính xác nonce đã ghi nhận ngay lập tức bị từ chối với `HTTP 401 (REPLAY_ATTACK_DETECTED)`.
3. **Loại bỏ hoàn toàn Fallback Secret không an toàn:**
   - Chuỗi `gari_local_guest_hmac_fallback_secret_32b` đã bị tiêu hủy 100% khỏi toàn bộ mã nguồn. Hệ thống tuân thủ thiết kế fail-closed hoàn toàn khi thiếu secret.
4. **Bảo mật Cookie Khách:**
   - Cookie `gari_guest` được đánh dấu đầy đủ cờ `HttpOnly`, `SameSite=Lax`, `Secure`, ngăn chặn rủi ro XSS đánh cắp định danh.
5. **CORS & HTTP Headers:**
   - Các header bảo mật tiêu chuẩn đã được kích hoạt: `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: strict-origin-when-cross-origin`.

### 4.2. Lỗ hổng An ninh Cấu hình Production (Production Configuration Vulnerability)
- **Rủi ro Nghiêm trọng:** Hiện tại, biến môi trường `GARI_GATEWAY_SECRET` **chỉ mới tồn tại trên Vercel Preview**.
- **Trên Vercel Production:** Biến này đang **`MISSING`**.
- Nếu bất kỳ ai chạy lệnh deploy Production lúc này, Vercel Edge Gateway trên Production sẽ lập tức rơi vào trạng thái Fail-Closed và trả về `HTTP 503 (GATEWAY_SECRET_UNCONFIGURED)` cho mọi request chẩn đoán và quota của người dùng thật.

---

## 5. Kế hoạch Rollback Production (Production Rollback Plan)

Trong trường hợp phát hành Production phát sinh sự cố, quy trình hoàn nguyên phải được thực hiện theo đúng thứ tự 5 bước sau mà không cần can thiệp mã nguồn:

### Bước 1: Rollback Vercel Deployment (Tức thì < 10 giây)
- Sử dụng Vercel CLI hoặc Dashboard để tái kích hoạt (Instant Rollback) deployment Production ổn định trước đó:
  ```powershell
  # Tìm ID của deployment production trước đó (ví dụ dpl_5ZeNdYsEvBFkp8x3Zytis2VZ8nXz)
  vercel rollback
  ```
- Hoặc truy cập Vercel Dashboard $\rightarrow$ Project `gari-team` $\rightarrow$ Deployments $\rightarrow$ Chọn bản deploy trước đó $\rightarrow$ Bấm **"Promote to Production"**.

### Bước 2: Rollback Biến Môi trường (Environment Variables)
- Nếu việc phát hành đã thêm hoặc sửa biến trên Production:
  ```powershell
  vercel env remove GARI_GATEWAY_SECRET production
  ```
- Khôi phục `VERCEL_BACKEND_API_URL` của Production về endpoint ổn định trước đó.

### Bước 3: Backend Worker Rollback
- Nếu worker đã cập nhật mã nguồn mới nhưng gặp lỗi runtime:
  ```powershell
  git checkout main  # hoặc commit ổn định trước đó
  .\STOP_GARI.bat
  .\START_GARI.bat
  ```

### Bước 4: Tương thích Cơ sở dữ liệu (Database Compatibility)
- Các thay đổi trong đợt incident recovery này **không làm thay đổi schema bảng `disease_detector.db`** (chỉ bổ sung bảng `gateway_replay_nonces.db` độc lập). Do đó, dữ liệu hoàn toàn tương thích ngược (Backward Compatible) 100% và không cần chạy migration rollback.

### Bước 5: Kiểm tra xác nhận sau Rollback
- Kiểm tra lại Production health:
  ```powershell
  curl -I https://gari-team.vercel.app/predict
  ```

---

## 6. Bảng Phân loại & Ma trận Rủi ro (Risk Taxonomy & Matrix)

| ID | Rủi ro phát hiện | Mức độ | Bằng chứng thực tế | Tác động (Impact) | Biện pháp xử lý (Remediation) | Trạng thái Chặn |
|---|---|:---:|---|---|---|:---:|
| **R-01** | **Thiếu `GARI_GATEWAY_SECRET` trên Vercel Production** | **CRITICAL** | Kiểm tra qua `vercel env ls`: Biến chỉ có tại Preview, Production hoàn toàn chưa có. | Nếu release lên Production, toàn bộ API chẩn đoán sẽ bị lỗi HTTP 503 fail-closed. | Cấu hình cùng chuỗi secret bảo mật vào Vercel Production trước khi thực hiện deploy. | **BLOCKER** |
| **R-02** | **Phụ thuộc Hạ tầng Máy trạm & Quick Tunnel** | **HIGH** | `cloudflared.log` ghi nhận account-less tunnel; URL thay đổi ngẫu nhiên mỗi lần chạy. | Mất điện, tắt máy hoặc khởi động lại sẽ làm sập toàn bộ dịch vụ AI trên Production. | Cần chuyển Backend lên Cloud Server cố định (VPS / Cloudflare Named Tunnel cố định / RunPod / EC2). | **BLOCKER (đối với SLA Production)** |
| **R-03** | **Timeout khi Mô hình Khởi động nguội (Cold Start)** | **HIGH** | Log ghi nhận ViT Model nạp mất 36.1s trên CPU, gây lỗi 504 Gateway Timeout ở lần gọi đầu. | Người dùng đầu tiên sau khi worker khởi động sẽ gặp lỗi chẩn đoán không thành công. | Bật cờ `MODEL_PRELOAD_ENABLED=true` trong script khởi động hoặc cấu hình warmup request trước khi mở traffic. | **HIGH RISK** |
| **R-04** | **Trừ Hạn ngạch khi Kết quả `crop_uncertain`** | **MEDIUM** | Thử nghiệm preview trừ lượt 5 $\rightarrow$ 4 dù điểm tin cậy chỉ đạt 25.46% và không ra bệnh. | Giảm trải nghiệm người dùng, gây khiếu nại từ nông dân vì mất lượt oan. | Cập nhật chính sách: Hoàn lượt hoặc không trừ quota khi trạng thái là `crop_uncertain`. | **RECOMMENDED FIX** |
| **R-05** | **Năng lực Phục vụ Đồng thời Thấp (Concurrency = 1)** | **MEDIUM** | Cấu hình `MAX_CONCURRENT_INFERENCES=1`, phần cứng CPU không có GPU acceleration. | Dễ nghẽn cổ chai và trả về 429 khi có trên 3 người dùng cùng lúc. | Giữ quy mô thử nghiệm giới hạn (Controlled Pilot) trước khi mở rộng đại trà. | **OPERATIONAL RISK** |

---

## 7. Kết luận Độc lập & Đề xuất Quyết định (Final Review Verdict)

### **`NOT READY — HIGH RISKS`**

*(Hệ thống Đạt chuẩn Kỹ thuật Mã nguồn nhưng Chưa sẵn sàng cho Vận hành Production Độc lập)*

### Lý giải Quyết định:
1. **Mã nguồn và Cơ chế Bảo mật đã hoàn thiện xuất sắc:** Các lỗi logic về trạng thái nút chẩn đoán, bypass trust boundary, giả mạo header và rò rỉ secret fallback đều đã được khắc phục triệt để và chứng minh thực tế qua 15/15 bài smoke test trên Preview.
2. **Tuy nhiên, 2 Rào cản Vận hành (Operational Blockers) ngăn cản việc release Production ngay lập tức:**
   - **Rào cản 1 (Cấu hình):** `GARI_GATEWAY_SECRET` chưa được thiết lập trên Vercel Production.
   - **Rào cản 2 (Kiến trúc):** Backend vẫn đang phụ thuộc vào máy trạm cá nhân qua Cloudflare Quick Tunnel tạm thời, chưa đáp ứng tiêu chuẩn tự động hóa và độ sẵn sàng 24/7 của một dịch vụ Production thực thụ.

### Điều kiện Tiên quyết để Chuyển sang `READY FOR PRODUCTION APPROVAL`:
1. Đồng bộ cấu hình `GARI_GATEWAY_SECRET` an toàn lên Vercel Production.
2. Chuyển đổi Cloudflare Quick Tunnel sang **Cloudflare Named Tunnel cố định** (hoặc triển khai worker lên máy chủ Cloud VPS có IP tĩnh).
3. Bật cơ chế **Model Preload** khi khởi động backend để triệt tiêu hoàn toàn độ trễ 36s gây lỗi timeout 504.
4. Điều chỉnh chính sách hạn ngạch: Không trừ lượt chẩn đoán khi cây trồng ở trạng thái không xác định (`crop_uncertain`).