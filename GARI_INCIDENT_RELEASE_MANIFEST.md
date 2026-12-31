# GARI — INCIDENT RELEASE DEPLOYMENT MANIFEST

**Document ID:** GARI-MANIFEST-REL-001  
**Target Environments:** Vercel Production (`https://gari-team.vercel.app`) & Local Windows Backend  
**Audit Date:** 2026-11-20  
**Release Gate Status:** **READY FOR MANUAL DEPLOYMENT**  

---

## 1. PHÂN LOẠI FILE & QUY TẮC TRIỂN KHAI

Hệ thống Gari kết hợp kiến trúc lưỡng diện (Hybrid Architecture):
1. **Cloud Edge Layer (Vercel):** Phục vụ giao diện tĩnh (`frontend2/`), tài nguyên static, và Edge Reverse Proxy Serverless (`api/[...path].js`).
2. **On-Premise AI Worker (Windows Laptop):** Chạy FastAPI (`api_server.py`), thực thi mô hình PyTorch/FastAI, quản lý database SQLite cục bộ và được expose qua Cloudflare Quick Tunnel.

Do đó, các file phát triển được phân chia nghiêm ngặt thành 3 nhóm:
- **Group 1 (Commit & Deploy Vercel):** Các file mã nguồn cho Edge Gateway và giao diện người dùng.
- **Group 2 (Commit & Deploy Local Worker):** Các file mã nguồn cho Backend FastAPI và module bảo mật ranh giới tin cậy.
- **Group 3 (DO NOT COMMIT / DO NOT DEPLOY):** Các artifact build cục bộ (`.vercel/output/`), database, file log, PID, test scripts và cache.

---

## 2. MA TRẬN RELEASE MANIFEST CHI TIẾT

| File Path | Vai trò kiến trúc | Loại file | Cần commit? | Cần deploy? | Lý do kỹ thuật |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `api/[...path].js` | Edge Gateway Reverse Proxy | **Source** | **CÓ** | **CÓ (Vercel)** | Xử lý stream 10MB, sanitize header giả mạo, xác thực cookie guest, và tính toán chữ ký HMAC-SHA256 Server-to-Server. |
| `frontend2/api/[...path].js` | Mirror Edge Proxy (Workspace sync) | **Source** | **CÓ** | **CÓ (Vercel)** | Đảm bảo đồng bộ bit-for-bit với root proxy khi Vercel build từ các context khác nhau. |
| `frontend2/predict.html` | Trang chẩn đoán bệnh cây trồng | **Source** | **CÓ** | **CÓ (Vercel)** | Sửa lỗi kẹt nút "Tiến hành kiểm tra lá" khi Quota 503; bỏ chặn unauthenticated client-side; cập nhật UI tiếng Việt. |
| `frontend2/localization.js` | Từ điển bản địa hóa tiếng Việt | **Source** | **CÓ** | **CÓ (Vercel)** | Chứa các thông điệp thông báo trạng thái Quota và chẩn đoán rõ ràng, thân thiện với nông dân. |
| `gari_trust_boundary.py` | Ranh giới tin cậy & Chống Replay | **Source** | **CÓ** | **CÓ (Local Worker)** | Xác thực độc lập chữ ký HMAC-SHA256 từ Gateway, lưu trữ nonce vào SQLite chuyên dụng chống replay đa process/restart. |
| `api_server.py` | FastAPI Backend & Quota Integration | **Source** | **CÓ** | **CÓ (Local Worker)** | Thay thế tin cậy header trần bằng `verify_gateway_request()` và `get_verified_guest_id()`. |
| `frontend2/.vercel/output/static/predict.html` | Build artifact cục bộ của predict.html | **Generated** | **KHÔNG** | **KHÔNG** | Nằm trong `.vercel` (bị `.gitignore` chặn). Vercel Cloud tự biên dịch từ `frontend2/predict.html`. |
| `frontend2/.vercel/output/static/localization.js` | Build artifact cục bộ của localization.js | **Generated** | **KHÔNG** | **KHÔNG** | Nằm trong `.vercel` (bị `.gitignore` chặn). Vercel Cloud tự phân phối file tĩnh gốc. |
| `frontend2/.vercel/output/functions/api/[...path].func/api/[...path].js` | Bundled serverless function artifact | **Generated** | **KHÔNG** | **KHÔNG** | Nằm trong `.vercel` (bị `.gitignore` chặn). Vercel Cloud tự đóng gói function từ `api/[...path].js`. |
| `database/gateway_replay_nonces.db` | CSDL SQLite lưu nonce chống replay | **Runtime Cache** | **KHÔNG** | **KHÔNG** | Bị `.gitignore` (`*.db`) chặn. Tự động sinh trên máy chạy worker; chỉ chứa nonce trong 300s TTL. |
| `database/disease_detector.db` | CSDL nghiệp vụ chính | **Database** | **KHÔNG** | **KHÔNG** | Database sản xuất, không commit hay can thiệp schema. |
| `logs/cloudflared.pid`, `logs/gari_tunnel_url.txt` | File trạng thái runtime | **Local Status** | **KHÔNG** | **KHÔNG** | File runtime sinh ra bởi script khởi động worker. |
| `scratch/test_*.py`, `scratch/test_*.js` | Kịch bản kiểm thử tự động | **Test / Dev** | **TÙY CHỌN** | **KHÔNG** | File kiểm thử nội bộ phục vụ verification gate, không cần thiết trên production runtime. |

---

## 3. GIẢI ĐÁP CÁC CÂU HỎI KIỂM TOÁN MANIFEST

### 3.1 Những file source nào bắt buộc phải commit?
Bắt buộc commit chính xác 6 file mã nguồn:
1. `api/[...path].js`
2. `frontend2/api/[...path].js`
3. `frontend2/predict.html`
4. `frontend2/localization.js`
5. `gari_trust_boundary.py`
6. `api_server.py`

### 3.2 Những file nào được build tự động?
- Toàn bộ thư mục `.vercel/output/` (bao gồm `static/` và `functions/`) được Vercel tự động build và bundle trên Cloud dựa vào cấu hình `vercel.json` và `package.json` khi có lệnh deploy / Git push.
- CSDL `database/gateway_replay_nonces.db` được module `gari_trust_boundary.py` tự động khởi tạo bảng khi worker nhận request đầu tiên.

### 3.3 Có cần commit `frontend2/.vercel/output/` không?
**TUYỆT ĐỐI KHÔNG.**
- `.vercel` đã được định nghĩa rõ ràng tại dòng 67 của `.gitignore`.
- Việc ép buộc commit (`git add -f`) thư mục `.vercel/output/` là sai lệch quy chuẩn phát triển (antipattern), có nguy cơ ghi đè mã nguồn bằng artifact cũ và gây xung đột Git không thể merge.

### 3.4 Có nguy cơ commit artifact cũ hoặc không đồng bộ không?
- Nếu chỉ commit các file trong thư mục mã nguồn (`api/`, `frontend2/`, root), **nguy cơ này bằng 0%**.
- Các bước kiểm tra SHA-256 đã xác minh mã nguồn hiện tại khớp 100% với artifact build thử nghiệm. Khi Vercel Cloud build từ mã nguồn mới, artifact sinh ra trên Cloud sẽ đồng nhất hoàn toàn.

### 3.5 Những file nào là generated, cache hoặc local-only?
- **Generated:** `frontend2/.vercel/output/**/*`
- **Cache / Runtime:** `database/gateway_replay_nonces.db`, `database/gateway_replay_nonces.db-wal`, `database/gateway_replay_nonces.db-shm`, `__pycache__/**/*`
- **Local-only:** `logs/gari_*.log`, `logs/cloudflared.log`, `logs/*.pid`, `logs/gari_tunnel_url.txt`

---

## 4. LỆNH GIT CHUẨN KHI THỰC HIỆN COMMIT THỦ CÔNG

```powershell
# 1. Staging các file nguồn Edge Gateway & Frontend
git add api/[...path].js
git add frontend2/api/[...path].js
git add frontend2/predict.html
git add frontend2/localization.js

# 2. Staging các file nguồn Backend Trust Boundary
git add gari_trust_boundary.py
git add api_server.py

# 3. Tạo commit phát hành duy nhất
git commit -m "fix(prod): resolve quota connection error, recover diagnosis button, and harden backend trust boundary"
```
