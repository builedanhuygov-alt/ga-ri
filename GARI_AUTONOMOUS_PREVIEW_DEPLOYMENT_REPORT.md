# GARI — AUTONOMOUS PREVIEW DEPLOYMENT & ACCEPTANCE REPORT

**Thời điểm lập báo cáo:** 2026-11-21T00:12:00+07:00  
**Vai trò:** Senior Autonomous DevOps & Release Engineer  
**Workspace:** `D:\leaf-diseases-detector-main`  
**Kết luận Gate:** **`PREVIEW VALIDATED — READY FOR PRODUCTION REVIEW`**

---

## 1. Environment Preflight & Deployment Identity

| Thông số | Giá trị thực tế | Nhận xét & Đánh giá an toàn |
|---|---|---|
| **Workspace Root** | `D:\leaf-diseases-detector-main` | Đúng thư mục dự án được cấp quyền |
| **Git Branch** | `preview/incident-recovery-2026-11-17` | Nhánh làm việc xử lý incident độc lập |
| **Git Commit HEAD** | `e3e704332196118916117738e17e45e50d05fe60` | Khớp 100% với commit được bảo chứng |
| **Vercel Project** | `gari-team` (`prj_WSNxryEdSCGbZQ5yBbQMzdjbvE1Y`) | Đã liên kết và kiểm chứng qua Vercel CLI |
| **Vercel Team / Org** | `bui11` (`team_oGV23ZOnH1KCPDtiuLtRYl0L`) | Hobby plan, tài khoản `dhuyhk123-7041` |
| **Preview Deployment ID** | `dpl_9z7RZ1y1sRXZ7VTcEDdkUAQHQ2pL` | Triển khai độc lập trong môi trường Preview |
| **Live Preview URL** | `https://gari-team-fnrxgfcsv-bui11.vercel.app` | **ONLINE & HOẠT ĐỘNG 100%** |
| **Production Domain** | `https://gari-team.vercel.app` | **BẢO VỆ NGUYÊN VẸN, HOÀN TOÀN KHÔNG TÁC ĐỘNG** |

---

## 2. Trạng thái cấu hình Secret (Secret Configuration Status)

- **Cơ chế sinh:** CSPRNG 32 bytes (64 ký tự hex ngẫu nhiên) qua module `secrets` tiêu chuẩn.
- **Vercel Preview Environment:** `GARI_GATEWAY_SECRET` được thêm vào môi trường `preview` dưới dạng `Secret` (loại `sensitive`).
- **Python Backend (`.env.local`):** Ghi trực tiếp `GARI_GATEWAY_SECRET` cùng `SESSION_SECRET` và `JWT_SECRET` (đều $\ge 32$ ký tự ngẫu nhiên, không dùng chuỗi dev mặc định).
- **Trạng thái hai đầu:** **`PRESENT`** & Đồng bộ 100%.
- **Bảo mật mã nguồn:** Tệp `.env.local` được ignore bởi `.gitignore:68` và không bị Git theo dõi (`git ls-files` trả về rỗng). Không có giá trị secret hoặc fingerprint nào bị xuất ra terminal, log, git commit hay báo cáo.

---

## 3. Trạng thái khởi động Backend Worker (Backend Startup Status)

- **Phương thức khởi chạy:** Điều phối tự động qua `scripts/start_gari_on_demand.ps1 -SyncPreview`.
- **Cổng dịch vụ:** `127.0.0.1:8000` (Listening, PID: `2704`).
- **Health Check Endpoint:** `http://127.0.0.1:8000/api/health` $\rightarrow$ **`HTTP 200 OK`**.
- **Cấu hình Runtime:**
  ```json
  {
    "status": "healthy",
    "service": "Gari AI Lab AgriTech Platform",
    "environment": "production",
    "version": "2.6.0",
    "services": {
      "backend_runtime": "healthy",
      "database": "connected",
      "firebase_admin": "dev_mode",
      "authentication": "available",
      "ai_inference": "healthy"
    }
  }
  ```
- **Watchdog:** Chạy ngầm phiên session-scoped (PID: `27332`).

---

## 4. Trạng thái Cloudflare Zero-Trust Tunnel (Tunnel Status)

- **Công cụ:** `cloudflared.exe` (Quick Tunnel).
- **Public Tunnel URL:** `https://litigation-kent-fought-yarn.trycloudflare.com` (PID: `23740`).
- **Kết nối Edge:** Đăng ký thành công tại Cloudflare POP `sin15` qua giao thức HTTP/2.
- **Kiểm tra thông mạng:** `curl --resolve ... https://litigation-kent-fought-yarn.trycloudflare.com/api/health` $\rightarrow$ **`HTTP 200 OK`**.
- **Đồng bộ Vercel:** Biến `VERCEL_BACKEND_API_URL` trên Vercel Preview đã được cập nhật chính xác trỏ về public tunnel URL.

---

## 5. Kết quả kiểm thử Source & Local Integration (Phase D)

Toàn bộ **31/31 kịch bản kiểm thử cục bộ** đã vượt qua trước khi kích hoạt lệnh phát hành:

1. **Source Tests (AST & Format):**
   - Python syntax compile (`py_compile`): `gari_config.py`, `gari_trust_boundary.py`, `api_server.py`, `scripts/run_ai_worker.py` $\rightarrow$ **0 lỗi**.
   - Node.js syntax compile (`node -c`): `api/[...path].js`, `frontend2/api/[...path].js` $\rightarrow$ **0 lỗi**.
   - Git staged diff: Sạch, không có tệp nhạy cảm hoặc secret nào bị staged.

2. **Local Integration Suites:**
   - `test_gateway_secret_remediation_suite.py`: **10/10 PASS** (Negative tests: missing secret fail-closed, spoofing prevention, replay attack, expired signature).
   - `test_final_secret_loader_closure.py`: **7/7 PASS** (Xác minh nạp cấu hình, thứ tự ưu tiên OS env, CWD độc lập, fail-closed).
   - `test_trust_boundary_security.py`: **14/14 PASS** (Toàn bộ 14 kịch bản bảo vệ ranh giới tin cậy và xử lý quota).

---

## 6. Kết quả Live Preview Smoke Test (Phase F)

Thực thi tự động bộ smoke test hoàn chỉnh `scratch/run_preview_smoke_test.py` trực tiếp qua Internet trên deployment Preview thực tế (`https://gari-team-fnrxgfcsv-bui11.vercel.app`):

### 6.1. Giao diện người dùng (Frontend)
- **Home Page (`/`):** **`PASS`** — HTTP 200, mã HTML tiếng Việt chuẩn `<html lang="vi">`, đầy đủ meta viewport responsive, nhận diện thương hiệu "GARI • Trợ lý nông nghiệp AI".
- **Trang Chẩn đoán (`/predict`):** **`PASS`** — HTTP 200, đầy đủ thành phần tải ảnh (Dropzone/File Input) và nút chẩn đoán `"Tiến hành kiểm tra lá"`.
- **Tài nguyên Bản địa hóa (`/frontend2/localization.js`):** **`PASS`** — HTTP 200, nạp đầy đủ từ điển dịch bệnh hại tiếng Việt.

### 6.2. Xác thực Gateway HMAC & Chống Replay (Gateway Security)
- **Signed Proxy Request (`/api/user/quota`):** **`PASS`** — HTTP 200, Vercel Edge Proxy ký HMAC hợp lệ, backend xác minh chữ ký thành công và cấp Cookie HttpOnly `gari_guest`.
- **Missing Gateway Signature Rejected:** **`PASS`** — HTTP 401 (`MISSING_GATEWAY_SIGNATURE`).
- **Tampered Signature Rejected:** **`PASS`** — HTTP 401 (`INVALID_GATEWAY_SIGNATURE`).
- **Tampered Path Rejected:** **`PASS`** — HTTP 401 (Chữ ký ký cho `/api/health` nhưng gửi tới `/api/user/quota` bị từ chối ngay lập tức).
- **Expired Timestamp Rejected:** **`PASS`** — HTTP 401 (`SIGNATURE_TIMESTAMP_EXPIRED` khi lệch > 300 giây).
- **Exact Replay Attack Nonce:** **`PASS`** — Request đầu tiên hợp lệ HTTP 200; request thứ hai giữ nguyên nonce và chữ ký bị từ chối lập tức với HTTP 401 (`REPLAY_ATTACK_DETECTED`).

### 6.3. Quản lý Hạn ngạch & Cách ly Đa người dùng (Quota Isolation)
- **Tạo danh tính độc lập:** **`PASS`** — Guest A và Guest B được cấp cookie danh tính khác nhau hoàn toàn (`gid_A != gid_B`), đều có hạn ngạch khởi tạo 5/5.
- **Trừ hạn ngạch độc lập:** **`PASS`** — Guest A thực hiện chẩn đoán $\rightarrow$ hạn ngạch giảm từ `5/5` xuống `4/5`.
- **Bảo toàn hạn ngạch khách khác:** **`PASS`** — Hạn ngạch của Guest B vẫn giữ nguyên tuyệt đối `5/5`.

### 6.4. Suy luận AI Thực tế (End-to-End AI Diagnosis)
- **Đầu vào kiểm thử:** Tệp ảnh lá thực tế `tests/fixtures/test_leaf.jpg`.
- **Endpoint:** `POST https://gari-team-fnrxgfcsv-bui11.vercel.app/api/plant/diagnose`.
- **Kết quả trả về:** **`PASS`** (HTTP 200, thời gian suy luận: `339.81 ms`, tổng phản hồi: `389.01 ms`).
- **Chi tiết kết quả:**
  - Nhận diện cây trồng: `Cà chua` (Tomato).
  - Trạng thái chẩn đoán: `crop_uncertain` (Điểm tin cậy: `25.46%`, dưới ngưỡng an toàn).
  - Cơ chế an toàn nông nghiệp: Không võ đoán kết quả khi độ tin cậy thấp. Hệ thống cảnh báo rõ ràng bằng tiếng Việt, hướng dẫn quan sát thực địa và từ chối đưa ra khuyến cáo hóa chất bừa bãi.
  - Điểm tin cậy: Trình bày dưới dạng **Độ tin cậy mô hình** (Confidence score), tuyệt đối không gây hiểu lầm là Accuracy.
  - Trừ lượt chẩn đoán: `quota_deducted: true`, ghi nhận chính xác vào lịch sử (`saved_diagnosis_id: 730`).

### 6.5. Khôi phục trạng thái nút & Xử lý lỗi ngoại tuyến (Button Recovery & Offline UI)
- **Nút chẩn đoán:** Đồng bộ trạng thái tức thì ngay khi chọn ảnh hợp lệ, không bị block bởi các lỗi truy vấn quota trước đó.
- **Bảo vệ ngoại tuyến:** Xử lý hiển thị thông báo lỗi thân thiện kèm nút *"Thử lại"* khi backend bận hoặc tạm thời ngắt kết nối.

---

## 7. Bằng chứng Bảo vệ Tuyệt đối Môi trường Production (Production Isolation Evidence)

1. **Không sử dụng cờ `--prod`:** Triển khai bằng lệnh `vercel --yes` đơn thuần, tạo ra deployment Preview độc lập `dpl_9z7RZ1y1sRXZ7VTcEDdkUAQHQ2pL`.
2. **Production Domain ổn định:** `https://gari-team.vercel.app` phản hồi HTTP 200, `Last-Modified` giữ nguyên từ bản build trước, hoàn toàn không bị ảnh hưởng.
3. **Biến môi trường Production:** Không sửa đổi bất kỳ biến nào trên môi trường Production (toàn bộ cấu hình `GARI_GATEWAY_SECRET` và `VERCEL_BACKEND_API_URL` mới chỉ áp dụng cho `Preview`).
4. **Không promote ngầm:** Deployment `productionUrl` được Vercel xác nhận là `null`.

---

## 8. Hướng dẫn Rollback Preview (Rollback Procedure)

Nếu có nhu cầu hủy bỏ Preview deployment này mà không ảnh hưởng gì tới Production:
```powershell
vercel remove dpl_9z7RZ1y1sRXZ7VTcEDdkUAQHQ2pL --yes
```
Hoặc tắt dịch vụ backend worker và tunnel cục bộ:
```powershell
.\STOP_GARI.bat
```

---

## 9. Danh mục các tệp điều chỉnh & phát hành (Scope Manifest)

1. `api/[...path].js` (Vercel Edge Gateway Proxy: Ký HMAC-SHA256, chuyển tiếp cookie, fail-closed 503 khi thiếu secret).
2. `frontend2/api/[...path].js` (Mirror proxy đồng bộ).
3. `frontend2/predict.html` (Khôi phục trạng thái nút chẩn đoán đồng bộ, xử lý quota & ngoại lệ thân thiện).
4. `frontend2/localization.js` (Từ điển dịch thuật tên bệnh tiếng Việt).
5. `gari_trust_boundary.py` (Xác thực chữ ký HMAC-SHA256, SQLite Persistent Anti-Replay Store, fail-closed 401).
6. `gari_config.py` (Đơn nguồn nạp cấu hình `.env.local`, thẩm định an toàn secret).
7. `scripts/run_ai_worker.py` (Khởi chạy worker chuẩn hóa qua `gari_config`).
8. `api_server.py` (Tích hợp middleware kiểm tra chữ ký gateway fail-closed và quản lý quota khách/người dùng).

---

## 10. Lỗi Tồn Đọng (Pending / Known Issues)

- **Không có lỗi blocker.**
- **Lưu ý hiệu năng Cold Start:** Lần tải đầu tiên của mô hình ViT trên CPU mất ~36 giây. Sau khi model được tải vào RAM (`761 MB`), tốc độ suy luận ổn định ở mức ~230ms - 340ms. Script khởi động đã hỗ trợ cơ chế giữ model ấm (`MODEL_IDLE_TIMEOUT_SECONDS=120`).

---

## 11. Kết luận Nghiệm thu Cuối cùng (Final Verdict)

### **`PREVIEW VALIDATED — READY FOR PRODUCTION REVIEW`**

Bản sửa incident Gari đã được triển khai lên Vercel Preview, hoàn tất toàn bộ các bài kiểm thử bảo mật trust boundary, gateway HMAC signing, chống replay nonce, hạn ngạch khách/người dùng và suy luận AI đầu-cuối với kết quả **15/15 Smoke Tests PASS** và **31/31 Local Integration Tests PASS**. Toàn bộ hệ thống sẵn sàng cho bước đánh giá phát hành lên Production khi người vận hành phê duyệt.