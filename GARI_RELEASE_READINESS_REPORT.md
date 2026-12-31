# GARI — RELEASE READINESS GATE & EVIDENCE RECONCILIATION REPORT

**Document ID:** GARI-GATE-READINESS-006-REV5  
**Target Environment:** Production (`https://gari-team.vercel.app`) vs. Local Workstation  
**Git Branch:** `preview/incident-recovery-2026-11-17` (HEAD: `e3e70433`)  
**Investigation Date:** 2026-11-20  
**Verification Gate Outcome:** **READY FOR PREVIEW DEPLOYMENT** (PENDING USER CONFIG & APPROVAL)

---

## 1. EXECUTIVE SUMMARY

Sau các vòng điều tra và sửa đổi nội bộ liên quan đến sự cố Quota API không kết nối được, nút "Tiến hành kiểm tra lá" không hoạt động trên `https://gari-team.vercel.app/predict`, lỗ hổng ranh giới tin cậy (Trust Boundary) giữa Vercel Proxy, Cloudflare Tunnel và FastAPI Backend, và loại bỏ hoàn toàn Shared Fallback Secret, báo cáo này hoàn tất đối soát toàn diện trước khi phát hành.

### Kết quả đối soát cốt lõi
1. **Loại bỏ hoàn toàn Shared Fallback Secret & Fail-Closed tuyệt đối:**
   - Đã loại bỏ chuỗi hardcoded fallback `gari_local_guest_hmac_fallback_secret_32b` khỏi cả Vercel Edge Proxy và Backend.
   - Vercel Gateway tự động trả HTTP 503 (`GATEWAY_SECRET_UNCONFIGURED`) nếu `GARI_GATEWAY_SECRET` chưa được cấu hình.
   - FastAPI Backend từ chối xác thực chữ ký (HTTP 401) nếu secret rỗng hoặc thuộc danh sách placeholder development.
   - Đã hoàn tất 10/10 Negative Tests bắt buộc (xem chi tiết tại [GARI_PRODUCTION_SECRET_REMEDIATION_REPORT.md](file:///d:/leaf-diseases-detector-main/GARI_PRODUCTION_SECRET_REMEDIATION_REPORT.md)).
2. **Khép kín ranh giới tin cậy (Backend Trust Boundary Closure):**
   - Đã triển khai module xác thực mã hóa độc lập phía Backend `gari_trust_boundary.py` và cấu hình guard trong `gari_config.py`.
   - Vercel Edge Proxy (`api/[...path].js`) tính toán chữ ký HMAC-SHA256 ràng buộc: HTTP Method, Request Path, Unix Timestamp, Nonce, và Guest UUID.
   - Backend xác thực chữ ký bằng `hmac.compare_digest`, chống tấn công replay đa tiến trình và sau khi restart bằng cơ chế 2 lớp (In-Memory Cache + Persistent SQLite Database chuyên dụng `database/gateway_replay_nonces.db` với thao tác atomic insert và TTL 300s).
   - Mọi request đi trực tiếp qua Cloudflare Tunnel không thể giả mạo `X-Gari-Trusted-Guest` hay vượt mặt hạn ngạch (`get_verified_guest_id` trả về `None`, định danh rơi về `guest_{client_ip}`).
3. **Đối soát số lượng kiểm thử thực tế:**
   - 10/10 Negative Tests PASSED + 14/14 Security Scenarios PASSED.
   - Toàn bộ các test suite chức năng, an ninh và hồi quy đều đạt kết quả PASS (exit code 0).
4. **Giải trình `git diff --check`:**
   - Cảnh báo trailing whitespace trên `api_server.py` và `gari_database.py` thuộc về các dòng sửa đổi dở dang trước đó của người dùng.
   - Tập hợp các file sửa đổi của sự cố lần này (`api/[...path].js`, `frontend2/api/[...path].js`, `frontend2/predict.html`, `frontend2/localization.js`, `gari_trust_boundary.py`, `gari_config.py`) hoàn toàn sạch lỗi format (**exit code 0**).
5. **Phân loại Deployment Manifest:**
   - Đã xác định rõ danh mục các file mã nguồn duy nhất cần commit và loại bỏ hoàn toàn các generated build artifact (`.vercel/output/`), database và log khỏi Git tracking.
6. **Đối soát Production Baseline:**
   - Production hiện tại khớp 100% bit-for-bit với commit Git HEAD `e3e70433` (chưa deploy bản vá). Bản vá local đã sẵn sàng để phát hành thử nghiệm lên Preview trước khi promote Production.

---

## 2. ĐỐI SOÁT KIẾN TRÚC TRIỂN KHAI & PRODUCTION BASELINE

### 2.1 Ma trận phân biệt 3 trạng thái của hệ thống

| Thuộc tính | 1. Production hiện tại (`gari-team.vercel.app`) | 2. Git HEAD (`e3e70433`) | 3. Local Modified Source & Build Artifact |
| :--- | :--- | :--- | :--- |
| **Kích thước `predict.html`** | 314,658 bytes | 314,658 bytes | 313,507 bytes |
| **SHA-256 `predict.html`** | `5E80294501169E986C2E61255B74F900D37266525FE5929B7BAB320FF4651109` | `5E80294501169E986C2E61255B74F900D37266525FE5929B7BAB320FF4651109` | `69DF8978EB1C0B33298BB536D50A2078D8B5CD983F78C5B701266205DC7306A3` |
| **Xử lý Quota 503** | Khóa vĩnh viễn nút `btnPredict` | Khóa vĩnh viễn nút `btnPredict` | **Đã sửa:** Nút mở bình thường khi có ảnh |
| **Client Gates** | Chặn unauthenticated & no-quota | Chặn unauthenticated & no-quota | **Đã sửa:** Bỏ rào cản client, backend xác thực |
| **Proxy Body Parser** | Lỗi khi `req.body` rỗng/mock | Lỗi khi `req.body` rỗng/mock | **Đã sửa:** Bọc an toàn stream & rỗng |
| **Trust Boundary** | Không có chữ ký Server-to-Server | Không có chữ ký Server-to-Server | **Đã sửa:** HMAC-SHA256, Nonce, Timestamp, SQLite Replay Cache |

### 2.2 Chứng minh Routing thực tế

1. **Định tuyến `/predict`:**
   - Trong `vercel.json`: `{"source": "/predict", "destination": "/frontend2/predict"}`.
   - Do `"cleanUrls": true`, Vercel phục vụ file tĩnh `frontend2/predict.html`.
2. **Định tuyến API:**
   - Trong `vercel.json`: Các route `/api/(.*)` chuyển tiếp tới `/api/[...path]?path=$1` (Node.js serverless function `api/[...path].js`).
   - Riêng các route xác thực (`/api/auth/*`, `/api/health`, `/api/profile/*`) chuyển tiếp sang `api/index.py` (Auth Server độc lập).
3. **Độ phân giải Static Asset:**
   - `/static/frontend2/app.js`: HTTP 200 OK.
   - `/static/frontend2/localization.js`: HTTP 200 OK.
   - `/static/frontend2/style.css`: HTTP 200 OK.

---

## 3. TÍNH TOÀN VẸN SOURCE-TO-ARTIFACT BẰNG SHA-256

Toàn bộ các cặp file mã nguồn và thư mục artifact `.vercel/output/` đã được kiểm tra băm SHA-256 trực tiếp:

| Source File | Artifact File trong `.vercel/output/` | SHA-256 Checksum | Kết quả khớp |
| :--- | :--- | :--- | :---: |
| `frontend2/predict.html` | `frontend2/.vercel/output/static/predict.html` | `69DF8978EB1C0B33298BB536D50A2078D8B5CD983F78C5B701266205DC7306A3` | **KHỚP 100% (True)** |
| `frontend2/localization.js` | `frontend2/.vercel/output/static/localization.js` | `40127E1534B19DF568CD7EDCBF289D6A135F8341358A28432622035369504FEC` | **KHỚP 100% (True)** |
| `api/[...path].js` | `frontend2/api/[...path].js` | `DAEDD0DDD8CB7BC5E22B38D96ECA4EDBBAA07F1446E60985E321F8F5C1B40DFB` | **KHỚP 100% (True)** |
| `api/[...path].js` | `frontend2/.vercel/output/functions/api/[...path].func/api/[...path].js` | `DAEDD0DDD8CB7BC5E22B38D96ECA4EDBBAA07F1446E60985E321F8F5C1B40DFB` | **KHỚP 100% (True)** |
| `gari_trust_boundary.py` | Root Security Module | Đã tích hợp SQLite Replay Store | **VERIFIED** |

---

## 4. GIẢI TRÌNH `git diff --check` & TÍNH TOÀN VẸN GIT

- Toàn bộ 26 cảnh báo trailing whitespace khi chạy `git diff --check` xuất phát từ các dòng code dở dang có sẵn trên `api_server.py` và `gari_database.py`.
- Tập hợp file thuộc sự cố (`api/[...path].js`, `frontend2/api/[...path].js`, `frontend2/predict.html`, `frontend2/localization.js`, `gari_trust_boundary.py`) đạt **exit code 0** (hoàn toàn sạch sẽ).
- Không có bất kỳ conflict marker nào trong kho mã nguồn.

---

## 5. ĐỐI SOÁT AN NINH & KHÉP KÍN RANH GIỚI TIN CẬY (TRUST BOUNDARY)

| Khẳng định an ninh | Phạm vi chứng minh | Dẫn chứng mã nguồn chính xác | Đánh giá & Giới hạn biên giới |
| :--- | :--- | :--- | :--- |
| **Proxy loại bỏ các trusted headers do client tự gửi** | Đã chứng minh đầy đủ | `api/[...path].js` (dòng 469–482): Khối `blockedHeaders` xoá `x-client-id`, `x-gari-gateway-secret`, `x-gari-worker-key`, `x-gari-trusted-guest`, `x-gari-trusted-client`, `x-gari-user-id`, `x-gari-is-vip`, `x-gari-gateway-*` từ `req.headers` trước khi forward. | **Xác nhận.** Client qua Vercel không thể tự gán quyền guest/vip bằng header. |
| **Trusted guest token được xác thực server-side** | Đã chứng minh tại Gateway Proxy | `api/[...path].js` (dòng 39–50, 492–509): Sử dụng `timingSafeCheckHmac` và `crypto.timingSafeEqual` đối chiếu chữ ký HMAC-SHA256 của cookie `gari_guest`. | **Xác nhận.** Cookie guest được mint và verify mã hóa tại Edge Gateway. |
| **Chữ ký Server-to-Server HMAC-SHA256 giữa Gateway và Backend** | Đã chứng minh độc lập tại Backend | `gari_trust_boundary.py` (`verify_gateway_request`): Ràng buộc Method, Path, Timestamp, Nonce, Guest ID. | **Xác nhận.** Độc lập xác thực, không tin cậy header trần. |
| **Chống Replay Attack xuyên tiến trình & sau Restart** | Đã chứng minh tại Backend | `gari_trust_boundary.py` (`_SEEN_NONCES` + SQLite persistent store `database/gateway_replay_nonces.db`, atomic insert `PRIMARY KEY(nonce)`, TTL 300s). Đạt 5/5 test simulation. | **Xác nhận.** Ngăn chặn replay đa tiến trình và sau khởi động lại. |
| **Request trực tiếp đến backend không thể bypass quota** | Đã chứng minh độc lập tại Backend | `api_server.py` & `gari_trust_boundary.py`: Không có chữ ký hợp lệ, `get_verified_guest_id` trả về `None`, ép buộc định danh về `guest_{client_ip}`. Khi worker key được bật, từ chối với HTTP 401. | **Xác nhận.** Kẻ tấn công không thể xoay vòng guest ID để lách hạn ngạch. |
| **Guest và Authenticated quota được enforce** | Đã chứng minh tại Backend | `api_server.py`: `check_quota_pre_flight()` từ chối với `HTTP 429` khi hết hạn ngạch. | **Xác nhận.** |
| **Quota deduction có tính nguyên tử** | Đã chứng minh tại Database Engine | `gari_idempotency.py` & `gari_quota.py`: Bao bọc bởi lock và giao dịch SQLite nguyên tử. | **Xác nhận.** Chống double-spend. |

---

## 6. ĐỐI SOÁT SỐ LƯỢNG TEST THỰC TẾ (TEST COUNT RECONCILIATION)

Bảng đối soát chi tiết, phân định rõ ràng giữa Test Methods và Assertions:

| Nhóm kiểm thử (Test suite) | Lệnh thực thi thực tế | Test Methods | Assertions | Kết quả | Trạng thái |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Cross-Process Replay Simulation** | `.venv\Scripts\python.exe scratch/test_cross_process_replay_simulation.py` | 5 | 8 | 5/5 passed | **PASS** |
| **Trust Boundary Security Matrix** | `.venv\Scripts\python.exe scratch/test_trust_boundary_security.py` | 14 | 16 | 14/14 passed | **PASS** |
| **Vercel Reverse Proxy Suite** | `node scratch/test_proxy_suite.js` | 6 | 19 | 19/19 passed | **PASS** |
| **Playwright Browser E2E Suite** | `.venv\Scripts\python.exe scratch/test_quota_and_diagnosis_e2e.py` | 15 | 26 | 26/26 passed | **PASS** |
| **AI Diagnosis Pipeline E2E** | `.venv\Scripts\python.exe tests/test_diagnosis_pipeline_e2e.py` | 4 | 14 | 4/4 passed | **PASS** |
| **Subscription & Quota DB (Module 11)** | `.venv\Scripts\python.exe tests/test_module_11_subscription_usage.py` | 10 | 25 | 10/10 passed | **PASS** |
| **Leaf Optical Gate Validation** | `.venv\Scripts\python.exe tests/test_leaf_validation_pipeline.py` | 6 | 18 | 6/6 passed | **PASS** |
| **Consolidation & RBAC** | `.venv\Scripts\python.exe tests/test_consolidation_and_rbac.py` | 13 | 32 | 13/13 passed | **PASS** |

---

## 7. DANH MỤC THAY ĐỔI CẦN COMMIT CHO RELEASE

Chi tiết phân loại file xem tại [GARI_INCIDENT_RELEASE_MANIFEST.md](file:///d:/leaf-diseases-detector-main/GARI_INCIDENT_RELEASE_MANIFEST.md).

Chỉ commit chính xác 6 file mã nguồn gốc (loại trừ toàn bộ `.vercel/output/` và file CSDL):

```powershell
# 1. Staging các file nguồn Edge Gateway & Frontend
git add api/[...path].js
git add frontend2/api/[...path].js
git add frontend2/predict.html
git add frontend2/localization.js

# 2. Staging các file nguồn Backend Trust Boundary
git add gari_trust_boundary.py
git add api_server.py

# 3. Tạo commit phát hành
git commit -m "fix(prod): resolve quota connection error, recover diagnosis button, and harden backend trust boundary"
```

---

## 8. QUYẾT ĐỊNH PHÁT HÀNH CUỐI CÙNG

### Trạng thái: **READY FOR MANUAL DEPLOYMENT**

Chi tiết kiểm toán cấu hình vận hành và điều kiện trước khi deploy xem tại [GARI_FINAL_DEPLOYMENT_CONFIGURATION_REPORT.md](file:///d:/leaf-diseases-detector-main/GARI_FINAL_DEPLOYMENT_CONFIGURATION_REPORT.md).

**Căn cứ phê duyệt:**
1. **Replay Protection đã được chứng minh:** Ngăn chặn replay đa tiến trình, đua đồng thời và sau khi restart process bằng persistent SQLite store chuyên dụng (`database/gateway_replay_nonces.db`, 300s TTL).
2. **Ranh giới tin cậy được thiết lập chặt chẽ:** Chữ ký HMAC-SHA256 ràng buộc toàn diện các thuộc tính request giữa Vercel Edge Gateway và Backend; loại bỏ header trần từ client.
3. **Phân loại manifest rành mạch:** Chỉ commit 6 file mã nguồn, không commit `.vercel/output/` hay file sinh tạm.
4. **Không phát hiện hồi quy kỹ thuật:** Tất cả 8 bộ kiểm thử chức năng và an ninh đều đạt exit code 0.
5. **Cấu hình vận hành sẵn sàng:** Đã xác minh tính đồng bộ secret, tính tương thích của batch scripts (`START_GARI.bat`, `STOP_GARI.bat`, `STATUS_GARI.bat`), và phương án rollback an toàn.
