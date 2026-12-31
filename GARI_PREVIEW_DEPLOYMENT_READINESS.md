# GARI — PREVIEW DEPLOYMENT READINESS REPORT

**Thời điểm lập báo cáo:** 2026-11-20T23:35:00+07:00 (Hiệu đính Smoke Test & Testing Tiers)  
**Đối tượng:** Thẩm định điều kiện triển khai môi trường Vercel Preview (`gari-team`)  
**Vai trò:** Senior Full-stack Engineer, React Engineer, FastAPI Engineer & Production Reliability Engineer  
**Kết luận Gate:** **`READY FOR USER CONFIGURATION`**

---

## 1. Phân định các cấp độ kiểm thử (Testing Tiers Definition)

Để bảo đảm tính minh bạch và tránh ngộ nhận kết quả kiểm định cục bộ với môi trường vận hành thực tế, hệ thống phân định rõ 4 cấp độ:

```mermaid
flowchart LR
    T1["1. SOURCE TESTED<br/>(Cú pháp, format, đơn vị)"] --> T2["2. LOCAL INTEGRATION TESTED<br/>(Proxy local, FastAPI, SQLite WAL)"]
    T2 --> T3["3. PREVIEW TESTED<br/>(Vercel Preview URL ↔ Laptop Worker)"]
    T3 --> T4["4. PRODUCTION TESTED<br/>(gari-team.vercel.app chính thức)"]
```

| Cấp độ kiểm thử (Tier) | Phạm vi & Môi trường thực hiện | Hiện trạng |
|---|---|:---:|
| **`SOURCE TESTED`** | Kiểm tra cú pháp AST (`py_compile`, `node -c`), format (`git diff --check`), unit functions độc lập. | **PASSED (100%)** |
| **`LOCAL INTEGRATION TESTED`** | Mô phỏng Node.js Edge Proxy ký HMAC ↔ Python Backend xác thực, persistent SQLite replay, fail-closed khi thiếu secret. | **PASSED (24/24 Scenarios)** |
| **`PREVIEW TESTED`** | Kiểm thử trên hạ tầng Vercel Preview thực tế (`https://gari-team-<hash>.vercel.app`) sau khi người dùng cấu hình secret và chạy `vercel`. | **PENDING USER CONFIG & DEPLOY** |
| **`PRODUCTION TESTED`** | Kiểm thử xác nhận trên tên miền Production chính thức (`https://gari-team.vercel.app`) sau khi hoàn tất nghiệm thu Preview. | **CHƯA THỰC HIỆN (LOCKED)** |

---

## 2. Phase 1 — Preflight Verification Results

Toàn bộ các điều kiện tiên quyết về mã nguồn và an ninh đã được đối soát thực tế:

| Hạng mục kiểm tra | Tiêu chuẩn đánh giá | Kết quả thực tế | Trạng thái |
|---|---|---|:---:|
| **Loại bỏ Fallback Secret** | Không còn bất kỳ chuỗi fallback hardcoded nào trong đường dẫn xác thực. | `gari_local_guest_hmac_fallback_secret_32b` đã bị loại bỏ 100% khỏi luồng chạy, được đưa vào danh sách cấm `DEFAULT_DEV_SECRETS`. | **VERIFIED** |
| **Đồng nhất quy tắc ký HMAC** | Node.js và Python phải tuân theo cùng một định dạng canonical string và thuật toán HMAC-SHA256. | Cùng định dạng `METHOD\|PATH\|TIMESTAMP\|NONCE\|IDENTITY`, digest hex 64 ký tự khớp 100% từng byte. | **VERIFIED** |
| **Middleware thẩm định chữ ký** | Backend phải xác thực chữ ký trước khi chấp nhận `X-Gari-Trusted-Guest`. | `worker_key_auth_middleware` fail-closed 401 khi có header Gateway mà chữ ký sai; `get_verified_guest_id` chỉ cấp danh tính guest khi `is_gateway_verified=True`. | **VERIFIED** |
| **Persistent SQLite Replay Store** | Nonce phải được lưu trữ bền vững, chống replay đa tiến trình và sau restart. | `database/gateway_replay_nonces.db` chạy SQLite WAL với `PRIMARY KEY(nonce)`, TTL 300 giây, vượt qua 6/6 test concurrency/restart. | **VERIFIED** |
| **Không có Secret trong Git** | Tệp nhạy cảm và secret không bị theo dõi bởi Git. | `.env.local` khớp rule `.env*` trong `.gitignore`, `git ls-files .env.local` rỗng, `git diff --cached` hoàn toàn sạch. | **VERIFIED** |
| **Tương thích Frontend ↔ Backend** | Frontend không chặn guest, nút chẩn đoán tự động active khi chọn ảnh, backend xử lý 413 Payload Too Large. | `updatePredictButtonState()` khôi phục nút bấm ngay khi chọn ảnh; mã lỗi 413 trả về toast hướng dẫn giảm dung lượng ảnh. | **VERIFIED** |

---

## 3. Phase 2 — Configuration Instructions for Operator

Theo nguyên tắc **Zero Secret Disclosure**, người vận hành tự thực hiện cấu hình theo checklist sau (tuyệt đối không để agent tự cấu hình hay truyền secret thật qua chat):

### Checklist cấu hình:

- [ ] **Bước 1: Sinh chuỗi secret ngẫu nhiên (tối thiểu 32 ký tự)**  
  Mở PowerShell trên máy trạm và chạy:
  ```powershell
  $secret = [System.Guid]::NewGuid().ToString("N") + [System.Guid]::NewGuid().ToString("N")
  Write-Host "Generated Secret (64 ký tự): $secret"
  ```
  *(Lưu ý: Không gửi chuỗi này vào Git, chat hay tài liệu công khai).*

- [ ] **Bước 2: Cấu hình trên Vercel Preview Environment**  
  Chạy lệnh Vercel CLI từ thư mục repository:
  ```powershell
  vercel env add GARI_GATEWAY_SECRET preview
  ```
  Khi được hỏi giá trị, dán chuỗi `$secret` vừa sinh ở Bước 1.

- [ ] **Bước 3: Cấu hình trên Backend cục bộ (`.env.local`)**  
  Mở tệp `.env.local` tại thư mục gốc repository (tệp này đã được `.gitignore` bảo vệ), thêm dòng:
  ```ini
  GARI_GATEWAY_SECRET=<chuỗi_secret_tương_ứng_đã_nhập_trên_Vercel>
  ```

- [ ] **Bước 4: Xác nhận trạng thái cấu hình (Không tiết lộ giá trị)**
  - Chạy lệnh kiểm tra Vercel:
    ```powershell
    vercel env ls
    ```
    *Xác nhận `GARI_GATEWAY_SECRET` xuất hiện ở trạng thái `Encrypted` / `Secret` cho môi trường `Preview`.*
  - Chạy lệnh kiểm tra Backend:
    ```powershell
    .venv\Scripts\python.exe -c "from pathlib import Path; p = Path('.env.local'); lines = [l.strip() for l in p.read_text(encoding='utf-8').splitlines() if l.strip().startswith('GARI_GATEWAY_SECRET=')]; print('STATUS:', 'PRESENT' if (lines and lines[0].split('=',1)[1].strip()) else 'MISSING')"
    ```
    *Xác nhận in ra: `STATUS: PRESENT`.*

---

## 4. Phase 3 — Vercel Project Linkage & Deployment Isolation

### 4.1. Đối soát thông tin Vercel Project Linkage thực tế
Đã kiểm tra cấu hình liên kết dự án trong `.vercel/project.json` và tài khoản Vercel CLI:
- **Project Name:** `gari-team`
- **Project ID:** `prj_WSNxryEdSCGbZQ5yBbQMzdjbvE1Y`
- **Team / Organization ID:** `team_oGV23ZOnH1KCPDtiuLtRYl0L` (Tương ứng Team: `bui11` - Bùi, Hobby plan)
- **User thực thi:** `dhuyhk123-7041`
- **Node Runtime:** `26.x`
- **Deployment Target:** **Preview Deployment** (độc lập, không alias).

### 4.2. Tính cô lập của Preview Deployment đối với Production
- Khi triển khai Preview, Vercel cấp phát một URL ngẫu nhiên độc lập:  
  `https://gari-team-<hash>-bui11.vercel.app`
- **Tên miền Production (`https://gari-team.vercel.app`) hoàn toàn KHÔNG bị tác động.** Alias production vẫn tiếp tục trỏ vào deployment hiện tại (`dpl_5ZeNdYsEvBFkp8x3Zytis2VZ8nXz`).
- Biến môi trường của Preview độc lập hoàn toàn với Production.
- Không có bất kỳ thay đổi nào đối với DNS, Cloudflare Tunnel hoặc cơ sở dữ liệu production.

### 4.3. Lệnh phát hành Preview chính xác:
Chạy lệnh sau tại thư mục gốc `D:\leaf-diseases-detector-main`:
```powershell
vercel
```
> [!CAUTION]
> **TUYỆT ĐỐI KHÔNG thêm cờ `--prod`.** Chỉ chạy duy nhất lệnh `vercel` để Vercel tạo Preview Deployment.

---

## 5. Phase 4 — Preview Smoke-Test Plan (Đã hiệu đính nghiêm ngặt)

Sau khi người vận hành hoàn thành Bước 2 và chạy `vercel`, tiến hành kiểm thử nghiệm thu bản Preview theo 10 kịch bản chi tiết:

### Kịch bản 1: Backend Health Probe
- **Mục tiêu:** Xác nhận FastAPI Backend và Cloudflare Tunnel đang hoạt động.
- **Thao tác:** Gửi request `GET /api/health` tới URL backend cục bộ `http://127.0.0.1:8000/api/health` hoặc URL tunnel công khai.
- **Tiêu chuẩn đạt:** Trả về HTTP 200 kèm JSON `{"status": "healthy"}`.

### Kịch bản 2: Gateway Signed Request
- **Mục tiêu:** Xác nhận Vercel Edge Proxy ký HMAC và chuyển tiếp thành công tới backend.
- **Thao tác:** Mở trang Preview `/predict` trên trình duyệt.
- **Tiêu chuẩn đạt:** Backend console ghi nhận: `[TRUST_BOUNDARY] Gateway signature verified successfully`. Dữ liệu hạn ngạch hiển thị trên giao diện người dùng.

### Kịch bản 3: Missing-Secret Fail-Closed (Thực hiện trong Isolated Environment)
- **Mục tiêu:** Chứng minh hệ thống fail-closed khi thiếu secret mà KHÔNG làm gián đoạn bản Preview đang chạy.
- **Quy tắc an toàn:** **TUYỆT ĐỐI KHÔNG xóa biến secret trên Vercel Preview.**
- **Thao tác:** Chạy bộ kiểm thử cô lập `scratch/test_gateway_secret_remediation_suite.py` (Test 01).
- **Tiêu chuẩn đạt:** Gateway trả về HTTP 503 (`GATEWAY_SECRET_UNCONFIGURED`) và Backend trả về HTTP 401.

### Kịch bản 4: Invalid / Tampered Signature Rejection
- **Mục tiêu:** Chứng minh request bị chỉnh sửa chữ ký hoặc header sẽ bị từ chối.
- **Thao tác:** Gửi request với chữ ký HMAC sai hoặc bị sửa đổi payload.
- **Tiêu chuẩn đạt:** Backend từ chối ngay với `HTTP 401 (INVALID_GATEWAY_SIGNATURE)`.

### Kịch bản 5: Exact Replay Nonce Rejection
- **Mục tiêu:** Chứng minh cơ chế chống phát lại chặn đứng request trùng lặp.
- **Thao tác:**
  1. Gửi Request 1 mang đầy đủ các header ký hợp lệ (`X-Gari-Gateway-Timestamp`, `X-Gari-Gateway-Nonce`, `X-Gari-Gateway-Signature`).
  2. Gửi lại Request 2 là **bản sao byte-for-byte y hệt Request 1** (cùng nonce, cùng timestamp, cùng chữ ký).
- **Tiêu chuẩn đạt:** Request 1 thành công (`HTTP 200 / VALID`), Request 2 lập tức bị từ chối với `HTTP 401 (REPLAY_ATTACK_DETECTED)`.

### Kịch bản 6: Guest Quota Isolation (Đa Guest Identity)
- **Mục tiêu:** Chứng minh hạn ngạch của các khách vãng lai (Guest) hoàn toàn độc lập, không bị trừ chéo.
- **Thao tác:**
  1. Mở Cửa sổ ẩn danh 1 (Guest A): Đọc hạn ngạch ban đầu (ví dụ $R_A$). Thực hiện 1 lượt chẩn đoán $\rightarrow$ Hạn ngạch của Guest A giảm còn $R_A - 1$.
  2. Mở Cửa sổ ẩn danh 2 (Guest B) trên profile trình duyệt khác: Nhận cookie `gari_guest` riêng (`gid_B \neq gid_A`). Đọc hạn ngạch của Guest B.
- **Tiêu chuẩn đạt:** Hạn ngạch của Guest B vẫn giữ nguyên $R_B$, không bị ảnh hưởng bởi việc Guest A đã tiêu thụ lượt.

### Kịch bản 7: Authenticated Quota & Role Privilege
- **Mục tiêu:** Xác minh hạn ngạch và quyền lợi gắn đúng theo tài khoản đăng nhập.
- **Thao tác:**
  1. Đăng nhập tài khoản Standard: Kiểm tra hạn ngạch hiển thị gắn theo định danh `user_<id>`, tuân thủ số lượt quy định của gói.
  2. Đăng nhập tài khoản VIP / Pro: Kiểm tra trạng thái `is_vip=True`, hạn ngạch không giới hạn (`is_unlimited=True`) hoặc hạn mức cao cấp, mở khóa toàn bộ các mô hình chẩn đoán chuyên sâu.
- **Tiêu chuẩn đạt:** Quyền và hạn ngạch phản ánh chính xác dữ liệu từ database người dùng.

### Kịch bản 8: Image Upload & Diagnosis Flow
- **Mục tiêu:** Kiểm tra trọn vẹn quy trình chẩn đoán từ frontend tới backend.
- **Thao tác:** Chọn ảnh lá cây $\rightarrow$ Bấm *"Tiến hành kiểm tra lá"*.
- **Tiêu chuẩn đạt:** Nút bấm hiển thị *"Đang xử lý..."*, quá trình phân loại hoàn tất và trả về kết quả chẩn đoán kèm tên bệnh tiếng Việt chính xác.

### Kịch bản 9: Offline Graceful Handling
- **Mục tiêu:** Kiểm tra trải nghiệm người dùng khi máy trạm AI offline.
- **Thao tác:** Tạm dừng worker (`STOP_GARI.bat`) và tải lại trang `/predict`.
- **Tiêu chuẩn đạt:** Giao diện hiển thị badge thông báo thân thiện *"Máy chủ AI hiện đang ngoại tuyến hoặc đang khởi động"* kèm nút *"Thử lại"*, không đơ hoặc sập ứng dụng.

### Kịch bản 10: Diagnose Button State Recovery
- **Mục tiêu:** Đảm bảo nút chẩn đoán không bao giờ bị kẹt ở trạng thái disabled.
- **Thao tác:** Thử nghiệm chẩn đoán thành công hoặc ngắt mạng để tạo lỗi.
- **Tiêu chuẩn đạt:** Sau khi luồng kết thúc hoặc gặp lỗi, nút bấm luôn tự động phục hồi về trạng thái active (`diagnosisRequest.status = 'idle'`) khi có ảnh được chọn.

---

## 6. Quy trình Rollback

Nếu bản Preview Deployment phát sinh lỗi kỹ thuật:
1. **Không tác động tới Production** (Production vẫn đang vận hành độc lập).
2. Xóa deployment Preview bị lỗi:
   ```powershell
   vercel remove <preview-url> --yes
   ```
3. Kiểm tra nhật ký lỗi trên dashboard Vercel và tiến hành hiệu chỉnh cục bộ.

---

## 7. Trạng thái Git & Danh mục tệp thay đổi

- **Trạng thái Git Index:** `git diff --cached` hoàn toàn sạch (0 tệp bị stage tự động).
- **Danh mục 8 tệp thuộc phạm vi phát hành:**
  1. `api/[...path].js` (Vercel Proxy Fail-Closed & HMAC Signing)
  2. `frontend2/api/[...path].js` (Mirror Proxy)
  3. `frontend2/predict.html` (Khôi phục trạng thái nút & Guest Quota flow)
  4. `frontend2/localization.js` (Bản dịch tiếng Việt tên bệnh cây trồng)
  5. `gari_trust_boundary.py` (Xác thực chữ ký & SQLite Persistent Replay Store)
  6. `gari_config.py` (Đơn nguồn nạp cấu hình `.env.local` & Production Guard)
  7. `scripts/run_ai_worker.py` (Khởi chạy worker chuẩn hóa qua `gari_config`)
  8. `api_server.py` (FastAPI Middleware tích hợp fail-closed và guest extraction)

---

## 8. Kết luận Gate

### **`READY FOR USER CONFIGURATION`**

Mã nguồn, proxy và backend đã sẵn sàng 100%. Hệ thống đang đợi người vận hành thực hiện các bước cấu hình secret theo Mục 3 trước khi kích hoạt lệnh `vercel`.
