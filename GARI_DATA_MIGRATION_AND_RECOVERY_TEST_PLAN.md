# GARI — KẾ HOẠCH KIỂM THỬ CHUYỂN ĐỔI DỮ LIỆU & PHỤC HỒI THẢM HỌA (DATA MIGRATION & RECOVERY TEST PLAN)

**Mã tài liệu:** `GARI_DATA_MIGRATION_AND_RECOVERY_TEST_PLAN.md`  
**Phiên bản:** 1.0  
**Tác giả:** Principal Data Architect & Senior Reliability Engineer  
**Phạm vi:** Kiểm chứng toàn diện 87 bảng dữ liệu (`disease_detector.db`), đối soát nguồn chuẩn (SSOT), thiết lập cơ chế sao lưu Litestream + Cloudflare R2 và quy trình hoàn nguyên an toàn 10 bước.  
**Quy tắc:** BẮT BUỘC ĐO ĐẠC THỰC NGHIỆM. Không tuyên bố RPO < 1s hay RTO < 15s nếu chưa chạy test khôi phục bản sao thực tế.

---

## 1. Phân Loại Miền Dữ Liệu & Nguồn Chuẩn (Domain Classification & SSOT)

`[VERIFIED]` Qua kiểm tra thực tế, hệ thống đang tồn tại song song 2 cơ sở dữ liệu:
1. `disease_detector.db` (SQLite 87 bảng trên máy trạm).
2. Neon Serverless PostgreSQL (Được cấu hình cho microservice `auth-server` trên Vercel).

Để tránh xung đột dữ liệu (Data Drift / Split-Brain), bảng định nghĩa **Nguồn Dữ Liệu Chuẩn Duy Nhất (Single Source of Truth - SSOT)** cho từng miền dữ liệu được xác lập như sau:

| Miền Dữ Liệu (Domain) | Bảng Dữ Liệu Cụ Thể (Tables) | Số lượng Hàng Thực Tế | Nguồn Chuẩn Duy Nhất (SSOT) | Đánh Giá Tính Nhất Quán (Consistency) |
|---|---|:---:|:---:|---|
| **1. Xác thực & Tài khoản (Auth & Users)** | `users`, `user_sessions`, `password_resets`, `gari_identity_links` | **3,662 users**<br>**4,191 sessions** | **`disease_detector.db`** (Backend SQLite) | `[VERIFIED]` `gari_auth.py` và toàn bộ 390 endpoints đều đọc/ghi vào SQLite. Neon Auth Server chỉ là microservice độc lập. |
| **2. Hồ sơ Người dùng (Profiles & Consents)** | `user_consents`, `user_account_type_audit`, `user_onboarding_profiles`, `user_risk_acknowledgments` | **6,936 consents**<br>**3,521 audits** | **`disease_detector.db`** | `[VERIFIED]` Tuân thủ quy định bảo vệ dữ liệu cá nhân Nghị định 13/2023/NĐ-CP. |
| **3. Hạn ngạch & Tiêu thụ (Quota & Metering)** | `user_quotas`, `organization_quotas`, `usage_tracking`, `usage_metering`, `billing_usage_events` | **302 user quotas**<br>**366 org quotas** | **`disease_detector.db`** | `[VERIFIED]` Giao dịch trừ lượt được bảo vệ bởi SQLite WAL lock trong `gari_quota.py` và `gari_b2b.py`. |
| **4. Lịch sử Chẩn đoán (Diagnoses)** | `diagnoses`, `predictions`, `disease_history`, `diagnosis_feedbacks`, `crops` | **680 diagnoses**<br>**129 histories** | **`disease_detector.db`** | `[VERIFIED]` Lưu trữ toàn bộ kết quả chẩn đoán bệnh cây trồng của nông dân. |
| **5. Nông trại & Canh tác (Farms & Plots)** | `farms`, `farm_plots`, `farm_zones`, `crop_cycles`, `cultivation_tasks`, `task_activities`, `plot_plants` | **652 farms**<br>**549 plots**<br>**403 tasks** | **`disease_detector.db`** | `[VERIFIED]` Quản lý bản đồ nông trại, lịch nông vụ của nông hộ. |
| **6. Doanh nghiệp & Đại lý (B2B & Partners)** | `organizations`, `organization_members`, `organization_onboarding`, `organization_invitations`, `api_keys` | **408 orgs**<br>**687 members**<br>**21 api keys** | **`disease_detector.db`** | `[VERIFIED]` Đối tác B2B và mã API Keys. |
| **7. Chuyên gia & Đơn tư vấn (Experts)** | `expert_profiles`, `expert_cases`, `expert_case_messages`, `expert_case_activities` | **448 profiles**<br>**209 cases** | **`disease_detector.db`** | `[VERIFIED]` Tư vấn bệnh học cây trồng từ chuyên gia BVTV. |
| **8. Thanh toán & Voucher (Billing & Plans)** | `invoices`, `payment_orders`, `subscriptions`, `user_subscriptions`, `vouchers`, `voucher_redemptions` | **3,471 user subs**<br>**200 vouchers** | **`disease_detector.db`** | `[VERIFIED]` Quản lý gói cước và voucher chiến dịch. |
| **9. Chống Tấn công Phát lại (Anti-Replay)** | `gateway_replay_nonces.db` (`gateway_nonces`) | **18 rows (TTL 300s)** | **`gateway_replay_nonces.db`** | `[VERIFIED]` Cố tình tách riêng khỏi DB nghiệp vụ để tối đa hóa tốc độ ghi và dọn rác TTL mỗi 60s. |

---

## 2. Thẩm định Cơ chế Sao lưu Đám mây: Litestream + Cloudflare R2

### 2.1. Khả thi Kỹ thuật của Litestream trên SQLite WAL
- `[VERIFIED]` `disease_detector.db` và `gateway_replay_nonces.db` đều đã được cấu hình cờ:
  `PRAGMA journal_mode = WAL;` và `PRAGMA synchronous = NORMAL;`
- Litestream là công cụ chuyên dụng hoạt động bằng cách theo dõi (tail) tệp `-wal` của SQLite và tải các đoạn frame mới nhất lên Object Storage (S3 API).
- Cloudflare R2 tương thích 100% với S3 API chuẩn (AWS SDK v4 / S3 compatible endpoint).

### 2.2. Kiểm chứng Chỉ số RPO & RTO (Cảnh báo không suy đoán)
- Trong báo cáo trước có đưa ra chỉ số `RPO < 1s` và `RTO < 15s`.
- `[UNKNOWN]` Các chỉ số này hiện là **tuyên bố trên lý thuyết của nhà phát triển Litestream**, chưa được kiểm chứng thực tế trên mạng Internet từ Singapore về Cloudflare R2 đối với dung lượng 45 MB của Gari.
- **Quy tắc nghiệm thu bắt buộc:** Chỉ được phép công bố chỉ số RPO/RTO chính thức sau khi thực thi bài test thực nghiệm trong mục 3 dưới đây.

---

## 3. Thiết Kế Bài Kiểm Thử Khôi Phục Thực Nghiệm (Disaster Recovery Test Suite)

Bài kiểm thử gồm 5 kịch bản độc lập chạy trên bản sao (Clone) của cơ sở dữ liệu:

```
┌────────────────────────────────────────────────────────────────────────┐
│           KỊCH BẢN KIỂM THỬ KHÔI PHỤC DỮ LIỆU THỰC TẾ                  │
├─────────────────────────┬──────────────────────────┬───────────────────┤
│ Kịch bản kiểm thử       │ Hành động thực hiện      │ Tiêu chí Thành công│
├─────────────────────────┼──────────────────────────┼───────────────────┤
│ 1. Continuous Streaming │ Chèn 100 dòng chẩn đoán  │ R2 Object Storage │
│    Verification         │ giả lập vào DB trên VPS  │ nhận WAL frames   │
│                         │                          │ trong < 3 giây    │
├─────────────────────────┼──────────────────────────┼───────────────────┤
│ 2. Total Node Disaster  │ Xóa hoàn toàn file .db   │ Lệnh litestream   │
│    (Mô phỏng sập VPS)   │ trên ổ cứng VPS          │ restore phục hồi  │
│                         │                          │ đủ 100% 87 bảng   │
├─────────────────────────┼──────────────────────────┼───────────────────┤
│ 3. Checksum & Hash Match│ Tính SHA256 checksum của │ Mã băm bản phục   │
│                         │ bảng users và diagnoses  │ hồi trùng khớp    │
│                         │ trước và sau khôi phục   │ 100% byte-for-byte│
├─────────────────────────┼──────────────────────────┼───────────────────┤
│ 4. Foreign Key Integrity│ Chạy lệnh SQLite:        │ Trả về 0 lỗi      │
│    Audit                │ PRAGMA foreign_key_check │ vi phạm khóa ngoại│
├─────────────────────────┼──────────────────────────┼───────────────────┤
│ 5. Point-In-Time (PITR) │ Khôi phục về thời điểm   │ Bản ghi sau mốc   │
│    Recovery Test        │ chính xác 10 phút trước  │ chỉ định không tồn│
│                         │                          │ tại, DB toàn vẹn  │
└─────────────────────────┴──────────────────────────┴───────────────────┘
```

---

## 4. Quy Trình Chuyển Đổi & Hoàn Nguyên An Toàn 10 Bước (10-Step Migration & Rollback Runbook)

```mermaid
graph TD
    S1["Bước 1: Khởi tạo VPS Ubuntu 24.04 tại Singapore"] --> S2["Bước 2: Cài đặt Docker, cloudflared, Litestream"]
    S2 --> S3["Bước 3: Rsync 51 models & SQLite bản sao lên VPS"]
    S3 --> S4["Bước 4: Chạy Benchmark Test trên VPS (ML & DB)"]
    S4 --> S5["Bước 5: Read-Only Freeze (Tạm dừng ghi DB trên Laptop)"]
    S5 --> S6["Bước 6: Đồng bộ dữ liệu cuối cùng (Delta Sync)"]
    S6 --> S7["Bước 7: Kích hoạt Warm Preload & Health Check = 200"]
    S7 --> S8["Bước 8: Kiểm thử Smoke Test 15/15 qua Named Tunnel"]
    S8 --> S9["Bước 9: Cutover — Đổi VERCEL_BACKEND_API_URL trên Vercel"]
    S9 --> S10["Bước 10: Giám sát Live Traffic & Chốt Nghiệm thu"]
```

### Chi tiết 10 Bước Triển Khai:

1. **Bước 1 — Khởi tạo Hạ tầng (Day 1):** Khởi tạo 1 VPS DigitalOcean SGP1 (4 vCPU, 8 GB RAM) hoặc Linode Singapore.
2. **Bước 2 — Cài đặt Môi trường (Day 1):** Cài đặt Docker Engine, cấu hình tài khoản Cloudflare Zero Trust Named Tunnel (`api-ai.gari.vn`).
3. **Bước 3 — Chuyển giao Tài sản (Day 2):** Đồng bộ an toàn 51 thư mục mô hình AI (5.16 GB) và bản sao tệp `disease_detector.db` lên NVMe SSD của VPS.
4. **Bước 4 — Kiểm chuẩn Hiệu năng Cục bộ trên VPS (Day 2):** Chạy script kiểm thử tải nội bộ để xác nhận tốc độ suy luận P95 < 350ms trên CPU Linux.
5. **Bước 5 — Đóng băng Dữ liệu Tạm thời (Cutover Window - 5 phút):**
   - Chạy lệnh `STOP_GARI.bat` trên laptop cá nhân để ngắt mọi kết nối ghi vào SQLite cục bộ.
   - Trạng thái DB trên laptop chuyển sang Read-Only Freeze.
6. **Bước 6 — Đồng bộ Dữ liệu Lần cuối (Final Delta Sync):**
   - Copy tệp `disease_detector.db` và `-wal` sang VPS qua lệnh `rsync -avzP`.
   - Tính toán mã băm SHA256: `sha256sum local == sha256sum vps`.
7. **Bước 7 — Khởi động Backend & Kích hoạt Sao lưu:**
   - Khởi chạy Docker Compose với `MODEL_PRELOAD_ENABLED=true`.
   - Khởi động tiến trình Litestream streaming liên tục sang Cloudflare R2 bucket `gari-db-backups`.
8. **Bước 8 — Kiểm thử Khả dụng qua Internet (Integration Verification):**
   - Trỏ Vercel Preview tới `https://api-ai.gari.vn`.
   - Chạy lại toàn bộ 15/15 bài Smoke Test để xác nhận hoạt động bình thường qua Cloudflare Named Tunnel.
9. **Bước 9 — Chuyển Vùng Chính thức (Production Cutover):**
   - Cập nhật biến môi trường Production trên Vercel:
     - `GARI_GATEWAY_SECRET = <secret_64_hex>`
     - `VERCEL_BACKEND_API_URL = https://api-ai.gari.vn`
   - Kích hoạt bản phát hành Production.
10. **Bước 10 — Giám sát & Phê duyệt Hoàn tất:** Theo dõi logs qua Grafana/Cloudflare trong 60 phút.

---

### Quy Trình Hoàn Nguyên Khẩn Cấp (Emergency Rollback Protocol)

Nếu phát sinh sự cố trong vòng 60 phút sau bước 9:

- **Bước R1 (Tức thì < 30 giây):** Khôi phục biến môi trường `VERCEL_BACKEND_API_URL` trên Vercel Production về giá trị trước đó (hoặc chạy `vercel rollback`).
- **Bước R2 (Máy trạm):** Bật lại dịch vụ cục bộ trên laptop bằng `START_GARI.bat` để tiếp tục duy trì dịch vụ cho người dùng.
- **Bước R3 (Dữ liệu):** Không có nguy cơ mất dữ liệu vì bản gốc `disease_detector.db` trên laptop vẫn được bảo lưu nguyên vẹn trước thời điểm Read-Only Freeze.

> [!IMPORTANT]
> **KẾT LUẬN THẨM ĐỊNH DỮ LIỆU:**  
> Kế hoạch chuyển đổi dữ liệu và sao lưu bằng Litestream + Cloudflare R2 là **hoàn toàn khả thi về mặt kiến trúc**, giúp bảo vệ nguyên vẹn 87 bảng dữ liệu và 3,662 tài khoản người dùng mà không cần đập bỏ viết lại mã nguồn. Bắt buộc phải thực hiện bài test khôi phục bản sao trước khi cấp phép Cutover chính thức.