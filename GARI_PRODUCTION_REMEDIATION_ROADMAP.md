# GARI — LỘ TRÌNH KHẮC PHỤC & CHUYỂN ĐỔI PRODUCTION (PRODUCTION REMEDIATION ROADMAP)

**Tài liệu:** `GARI_PRODUCTION_REMEDIATION_ROADMAP.md`  
**Phiên bản:** 1.0  
**Tác giả:** Principal Cloud Architect & Senior Release Engineer  
**Trạng thái:** ARCHITECTURAL DESIGN (READ-ONLY)

---

## 1. Thiết kế Chuyển đổi Cơ sở Dữ liệu & Đảm bảo Tính toàn vẹn (Phase D)

Hệ thống Gari hiện có 2 cơ sở dữ liệu với bản chất hoàn toàn khác biệt:

```
┌────────────────────────────────────────────────────────┐
│                   HỆ DỮ LIỆU GARI                     │
├──────────────────────────┬─────────────────────────────┤
│   database/              │   database/                 │
│   disease_detector.db    │   gateway_replay_nonces.db  │
│   (87 Bảng Nghiệp vụ)    │   (1 Bảng Bảo mật Nonce)    │
│   • 3,662 Users          │   • Cửa sổ TTL: 300 giây    │
│   • 652 Farms            │   • WAL Mode tốc độ cao     │
│   • 680 Diagnoses        │   • Xóa bản ghi cũ mỗi 60s  │
└────────────┬─────────────┴──────────────┬──────────────┘
             │                            │
             ▼                            ▼
   [ Chiến lược Lưu trữ ]       [ Chiến lược Lưu trữ ]
   • Giai đoạn 1: SQLite +      • GIỮ NGUYÊN SQLITE
     Litestream sang R2           trên máy chủ backend.
   • Giai đoạn 2: Migrate         Không đưa lên Cloud DB
     toàn bộ sang PostgreSQL      để tránh trễ mạng (I/O).
```

### 1.1. Chiến lược Giai đoạn 1: SQLite + Litestream Continuous Streaming (Khuyến nghị triển khai ngay)
- **Cơ chế:** Sử dụng công cụ mã nguồn mở chuẩn công nghiệp **Litestream** (chuyên dụng cho SQLite).
- **Nguyên lý hoạt động:** Litestream chạy như một tiến trình song song (Sidecar/Daemon), theo dõi SQLite Write-Ahead Log (WAL) và sao lưu liên tục từng thay đổi (RPO < 1 giây) sang **Cloudflare R2** hoặc **AWS S3**.
- **Ưu điểm vượt trội:**
  1. **Không thay đổi mã nguồn:** Giữ nguyên 100% mã lệnh SQLite trong `gari_database.py` và 87 bảng dữ liệu.
  2. **Chi phí gần như bằng 0:** Cloudflare R2 miễn phí 10 GB lưu trữ và miễn phí toàn bộ băng thông tải ra.
  3. **Khôi phục thảm họa (Disaster Recovery):** Nếu máy chủ VPS bị hỏng hoàn toàn, chỉ cần 1 lệnh `litestream restore` là toàn bộ cơ sở dữ liệu 87 bảng được phục hồi nguyên vẹn trong < 15 giây.

### 1.2. Chiến lược Giai đoạn 2: Di chuyển sang Managed PostgreSQL (Neon)
- **Công cụ:** `pgloader` với tệp cấu hình mapping kiểu dữ liệu an toàn:
  - SQLite `INTEGER` $\rightarrow$ PostgreSQL `BIGINT`
  - SQLite `DATETIME` $\rightarrow$ PostgreSQL `TIMESTAMPTZ`
  - SQLite `TEXT (JSON)` $\rightarrow$ PostgreSQL `JSONB`
- **Quy trình nghiệm thu tính toàn vẹn (Integrity Verification Protocol):**
  1. Đối soát số lượng hàng (Row-count checksum) trên toàn bộ 87 bảng: `COUNT(*) sqlite == COUNT(*) pg`.
  2. Đối soát băm dữ liệu mẫu (Sample Hash Verification) trên bảng quan trọng: `users`, `diagnoses`, `user_quotas`.
  3. Kiểm tra tính toàn vẹn khóa ngoại (Foreign Key Integrity Check) đảm bảo không có bản ghi mồ côi.

---

## 2. Rà soát & Điều chỉnh Chính sách Hạn ngạch (Phase E: Quota Policy Matrix)

Dưới đây là ma trận chính sách trừ hạn ngạch công bằng, minh bạch, cân bằng giữa chi phí tính toán AI và trải nghiệm thực địa của nông dân:

| Tình huống kiểm tra | Trạng thái hệ thống | Mã kết quả | Hành vi Trừ Hạn ngạch Đề xuất | Giải thích & Rationale Nghiệp vụ |
|---|---|---|:---:|---|
| **1. Lỗi hệ thống** | Lỗi nội bộ server, timeout | `HTTP 500, 502, 504` | **KHÔNG TRỪ (False)** | Lỗi do hạ tầng, tuyệt đối không phạt người dùng. |
| **2. Ảnh không hợp lệ** | Không phát hiện được lá, ảnh mờ, tối | `IMAGE_QUALITY_LOW` | **KHÔNG TRỪ (False)** | Đã hoạt động tốt trên Preview. Bảo vệ lượt cho nông dân khi chụp lỗi. |
| **3. Không xác định được cây** | Lá hợp lệ, nhưng AI nhận diện cây < 45% | `crop_uncertain` | **CẤP VOUCHER THỬ LẠI MIỄN PHÍ** *(Hoặc KHÔNG TRỪ)* | **Khắc phục bất cập hiện tại:** Người dùng nhận hướng dẫn chụp lại hoặc chọn cây thủ công mà không mất lượt. |
| **4. Bệnh hại chưa chắc chắn** | Nhận diện đúng cây, nhưng vết bệnh < 45% | `disease_uncertain` | **TRỪ HẠN NGẠCH (True)** + Kèm tư vấn chuyên gia | Đã tiêu thụ toàn bộ tài nguyên tính toán 2 mô hình; hệ thống cung cấp giá trị cảnh báo an toàn IPM và hướng dẫn theo dõi. |
| **5. Chẩn đoán thành công** | Xác định rõ cây và bệnh với độ tin cậy $\ge 45\%$ | `success: true` | **TRỪ HẠN NGẠCH (True)** | Luồng nghiệp vụ chuẩn thành công trọn vẹn. |
| **6. Gửi lại cùng một ảnh** | Trùng hash ảnh trong ngày | `idempotency_cached` | **KHÔNG TRỪ THÊM (False)** | Trả kết quả từ bộ đệm Idempotency, không tốn tài nguyên GPU/CPU mới. |

---

## 3. Kiến trúc Bảo mật Production Toàn diện (Phase F)

1. **Xoay vòng Secret không gián đoạn (Zero-Downtime Secret Rotation):**
   - File `gari_trust_boundary.py` đã hỗ trợ cơ chế song song: `GARI_GATEWAY_SECRET` (Khóa hiện tại) và `GARI_GATEWAY_SECRET_PREVIOUS` (Khóa cũ).
   - Quy trình xoay vòng: Cấu hình khóa mới vào `GARI_GATEWAY_SECRET` và chuyển khóa cũ sang `_PREVIOUS` $\rightarrow$ Triển khai $\rightarrow$ Chờ 10 phút để toàn bộ request đang bay hoàn tất $\rightarrow$ Xóa khóa cũ.
2. **Bảo mật Tầng Giao vận (Zero Open Ports):**
   - Cloudflare Named Tunnel đóng vai trò reverse proxy bảo mật. VPS không cần mở bất kỳ port inbound nào (Port 80, 443 đóng hoàn toàn). Chỉ có tiến trình `cloudflared` tạo outbound tunnel mã hóa TLS tới Cloudflare Edge.
3. **Chống giả mạo & Tấn công phát lại (Anti-Spoofing & Anti-Replay):**
   - Chữ ký HMAC-SHA256 ràng buộc chặt chẽ 5 tham số: Method, Path, Timestamp, Nonce, Identity.
   - Nonce lưu tại SQLite WAL cục bộ với chỉ mục `PRIMARY KEY`. Ngăn chặn triệt để tấn công phát lại.
4. **Bảo vệ Dữ liệu Đầu vào (File Upload Hardening):**
   - Giới hạn kích thước tệp nghiêm ngặt: 15 MB.
   - Kiểm tra magic bytes và định dạng MIME thực tế bằng `PIL.Image.verify()`, ngăn chặn mã độc nhúng vào tệp ảnh.

---

## 4. Lộ trình Triển khai 8 Giai đoạn (Phase G: Migration Roadmap)

```mermaid
gantt
    title LỘ TRÌNH CHUYỂN ĐỔI BACKEND GARI PRODUCTION (ROADMAP)
    dateFormat  YYYY-MM-DD
    section Chuẩn bị & Hạ tầng
    Stage 0 - Architecture & Config Prep :2026-11-22, 2d
    Stage 1 - Provisioning VPS & Tunnel   :2026-11-24, 2d
    section Triển khai & Tối ưu
    Stage 2 - Deploy Containerized Backend:2026-11-26, 2d
    Stage 3 - Replicate Data & Backup    :2026-11-28, 2d
    Stage 4 - ML Warm Serving Optimization:2026-11-30, 2d
    section Kiểm thử & Chuyển vùng
    Stage 5 - Preview Live Verification  :2026-12-02, 2d
    Stage 6 - Load & Reliability Testing :2026-12-04, 2d
    Stage 7 - Production Cutover & Signoff:2026-12-06, 1d
```

### Chi tiết Từng Giai đoạn Triển khai:

#### **Stage 0: Chuẩn bị Cấu hình & Môi trường (Stage 0: Architecture Preparation)**
- **Nhiệm vụ:**
  - Chuẩn bị Dockerfile chuẩn hóa cho Gari Backend (Python 3.11/3.13, PyTorch CPU, dependencies).
  - Soạn thảo tệp cấu hình `docker-compose.yml` cho worker, tunnel và litestream.
- **Phụ thuộc:** Workspace hiện tại.
- **Chi phí:** $0.
- **Tiêu chuẩn nghiệm thu:** Image Docker build thành công, pass toàn bộ unit tests nội bộ.

#### **Stage 1: Khởi tạo Máy chủ Đám mây & Named Tunnel (Stage 1: Cloud Provisioning)**
- **Nhiệm vụ:**
  - Đăng ký máy chủ VPS Hetzner CPX31 (4 vCPU, 8 GB RAM, 160 GB NVMe) hoặc DigitalOcean Droplet tương đương tại Region gần Việt Nam (Singapore / Frankfurt / Ashburn).
  - Cài đặt `cloudflared` và tạo Cloudflare Named Tunnel cố định trỏ về `api-ai.gari.vn`.
- **Phụ thuộc:** Tài khoản Cloudflare Zero Trust.
- **Chi phí:** ~$15.00/tháng.
- **Tiêu chuẩn nghiệm thu:** Lệnh `cloudflared tunnel run` kích hoạt thành công, tunnel hiển thị trạng thái `HEALTHY` trên Cloudflare Dashboard.

#### **Stage 2: Triển khai Backend lên Máy chủ (Stage 2: Backend Deployment)**
- **Nhiệm vụ:**
  - Đồng bộ 51 file model (`5.16 GB`) lên ổ cứng NVMe của VPS qua `rsync` có mã hóa SSH.
  - Khởi chạy container FastAPI qua Docker Compose hoặc Systemd service tự hành.
- **Phụ thuộc:** Hoàn thành Stage 1.
- **Chi phí:** $0.
- **Tiêu chuẩn nghiệm thu:** Endpoint `https://api-ai.gari.vn/api/health` trả về `HTTP 200 OK` (Healthy).

#### **Stage 3: Đồng bộ Dữ liệu & Thiết lập Sao lưu (Stage 3: Data Replication & Backup)**
- **Nhiệm vụ:**
  - Sao chép tệp `disease_detector.db` (3,662 users, 87 tables) từ máy trạm lên VPS.
  - Cấu hình Litestream streaming WAL liên tục sang Cloudflare R2 bucket.
- **Phụ thuộc:** Bucket Cloudflare R2.
- **Chi phí:** ~$0.02/tháng.
- **Tiêu chuẩn nghiệm thu:** Thực hiện thay đổi dữ liệu thử nghiệm trên VPS $\rightarrow$ kiểm tra R2 thấy snapshot được cập nhật trong < 5 giây.

#### **Stage 4: Tối ưu hóa ML Serving (Stage 4: ML Serving Optimization)**
- **Nhiệm vụ:**
  - Cấu hình `MODEL_PRELOAD_ENABLED=true` và `MAX_CACHED_MODELS=4`.
  - Cấu hình `torch.set_num_threads(4)`.
  - Cập nhật chính sách hạn ngạch: Không trừ lượt khi kết quả là `crop_uncertain`.
- **Phụ thuộc:** Hoàn thành Stage 2.
- **Chi phí:** $0.
- **Tiêu chuẩn nghiệm thu:** Lần chẩn đoán đầu tiên sau boot hoàn thành trong < 500ms (triệt tiêu 100% lỗi 504 cold-start).

#### **Stage 5: Tích hợp Preview & Nghiệm thu Kỹ thuật (Stage 5: Preview Integration)**
- **Nhiệm vụ:**
  - Cập nhật biến môi trường trên Vercel Preview:
    `VERCEL_BACKEND_API_URL = https://api-ai.gari.vn`
  - Thực thi lại toàn bộ 15/15 bài Preview Smoke Tests.
- **Phụ thuộc:** Vercel CLI.
- **Chi phí:** $0.
- **Tiêu chuẩn nghiệm thu:** 15/15 bài test đạt PASS 100% khi chạy đối ứng với VPS đám mây độc lập.

#### **Stage 6: Kiểm thử Tải & Độ bền (Stage 6: Load & Reliability Testing)**
- **Nhiệm vụ:**
  - Chạy kịch bản kiểm thử tải (Stress test) mô phỏng 10 người dùng gửi ảnh đồng thời.
  - Kiểm tra độ ổn định bộ nhớ (Memory leak test) sau 1,000 lượt suy luận liên tục.
- **Phụ thuộc:** Bộ công cụ Locust hoặc k6.
- **Chi phí:** $0.
- **Tiêu chuẩn nghiệm thu:** Tỷ lệ lỗi < 0.1%, RAM duy trì ổn định dưới 3.0 GB, không có tiến trình nào bị OOM-Killed.

#### **Stage 7: Chuyển đổi Production (Stage 7: Production Cutover)**
- **Nhiệm vụ:**
  - Cấu hình `GARI_GATEWAY_SECRET` lên Vercel Production.
  - Cập nhật `VERCEL_BACKEND_API_URL` của Production sang `https://api-ai.gari.vn`.
  - Thực hiện lệnh triển khai Vercel Production (`vercel --prod`).
  - Tắt dịch vụ backend trên laptop cá nhân (`STOP_GARI.bat`).
- **Phụ thuộc:** Phê duyệt chính thức của Hội đồng Quản trị / Tech Lead.
- **Chi phí:** $0.
- **Tiêu chuẩn nghiệm thu:** `https://gari-team.vercel.app` hoạt động độc lập 24/7 mà không cần laptop cá nhân bật máy.

---

## 5. Kết luận Điều hành & Báo cáo Tổng kết (Executive Summary)

### 1. KIẾN TRÚC ĐỀ XUẤT (RECOMMENDED ARCHITECTURE)
**Phương án A:** Vercel Edge Frontend/Proxy + Cloudflare Zero-Trust Named Tunnel (`api-ai.gari.vn`) + Dedicated Linux VPS (4 vCPU / 8 GB RAM / 160 GB NVMe) + Docker Compose + SQLite tích hợp Litestream Streaming sang Cloudflare R2.

### 2. CHI PHÍ VẬN HÀNH HÀNG THÁNG (ESTIMATED MONTHLY COST)
- **Máy chủ VPS (Hetzner CPX31):** **$15.00 / tháng** (~380,000 VNĐ).
- **Cloudflare Zero-Trust Tunnel:** **$0.00** (Free Tier).
- **Lưu trữ Sao lưu Cloudflare R2:** **~$0.05 / tháng** (~1,200 VNĐ).
- **Vercel Frontend & Serverless:** **$0.00** (Hobby/Pro hiện có).
- 👉 **TỔNG CỘNG:** **~$15.05 / THÁNG (Khoảng 380,000 VNĐ / tháng)** cho một hệ thống độc lập 24/7 có năng lực phục vụ hàng chục ngàn nông dân.

### 3. ĐỘ PHỨC TẠP CHUYỂN ĐỔI (MIGRATION COMPLEXITY)
- **Mức độ:** **THẤP – TRUNG BÌNH (Low-to-Medium)**.
- Không phải viết lại 390 API endpoints; không phải đập bỏ 87 bảng SQLite; không phải huấn luyện lại 51 mô hình AI; chỉ đơn thuần là chuyển đổi môi trường thực thi (Environment Migration) từ Windows sang Linux Container có kiểm soát.

### 4. TOP 5 RỦI RO CẦN QUẢN TRỊ (TOP 5 RISKS)
1. **Lệch đường truyền khi Cutover:** Đổi endpoint backend trên Vercel Production khi VPS chưa nạp xong model có thể gây gián đoạn dịch vụ vài chục giây. *(Khắc phục: Warmup VPS trước khi trỏ DNS/Vercel Env).*
2. **Xung đột Khóa Bí mật HMAC:** Không khớp `GARI_GATEWAY_SECRET` giữa Vercel Production và VPS sẽ gây lỗi 401/503 hàng loạt. *(Khắc phục: Dùng cùng token CSPRNG 64 hex đã sinh).*
3. **Tràn RAM khi Nạp nhiều Model:** Nếu người dùng yêu cầu chẩn đoán nhiều loại cây trồng khác nhau cùng lúc, việc nạp quá nhiều model có thể gây OOM. *(Khắc phục: Giới hạn cứng `MAX_CACHED_MODELS=4` và `MAX_PROCESS_MEMORY_MB=2800`).*
4. **Mất đồng bộ Dữ liệu Lịch sử:** Nếu người dùng vẫn thao tác trên laptop trong lúc đang chuyển dữ liệu sang VPS. *(Khắc phục: Chạy `STOP_GARI.bat` trên laptop ngay trước khi copy file database).*
5. **Độ trễ Mạng Quốc tế:** VPS đặt quá xa Việt Nam (ví dụ US/EU) có thể tăng thêm 150-200ms mạng. *(Khắc phục: Ưu tiên chọn Datacenter tại Singapore).*

### 5. BƯỚC THỰC HIỆN ĐẦU TIÊN (FIRST IMPLEMENTATION STEP)
> Khởi tạo máy chủ VPS Linux (4 vCPU / 8 GB RAM) và thiết lập tài khoản Cloudflare Zero Trust để tạo Named Tunnel cố định `api-ai.gari.vn` (Thực thi **Stage 1** theo lộ trình).

*(Tài liệu này thuần túy là thiết kế kiến trúc kỹ thuật độc lập theo chế độ READ-ONLY. Không có bất kỳ thay đổi nào được tự ý áp dụng lên mã nguồn hoặc môi trường Production hiện hành).*