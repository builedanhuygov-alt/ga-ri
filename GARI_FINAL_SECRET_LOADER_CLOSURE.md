# GARI — FINAL SECRET LOADER CLOSURE REPORT

**Thời điểm lập báo cáo:** 2026-11-20T23:20:00+07:00  
**Đối tượng:** Thẩm định và đóng hoàn tất cơ chế nạp secret (`.env.local` ↔ `gari_config.py` ↔ `api_server.py`)  
**Vai trò:** Senior Full-stack Engineer, React Engineer, FastAPI Engineer & Production Reliability Engineer  
**Kết luận Gate:** **`VERIFIED`**

---

## 1. Kết quả xác minh `.env.local` thực tế

### 1.1. Kiểm tra cấu hình đường dẫn và loader
- **Loader được sử dụng:** Hàm `_load_env_file(filepath: Path)` tại `gari_config.py` (L23–40).
- **Đường dẫn tệp:** Cả `gari_config.py` và `scripts/run_ai_worker.py` đều giải quyết đường dẫn tuyệt đối dựa trên vị trí tệp mã nguồn:
  - Trong `gari_config.py`: `ROOT_DIR = Path(__file__).resolve().parent` $\rightarrow$ `D:\leaf-diseases-detector-main`.
  - Trong `scripts/run_ai_worker.py`: `ROOT_DIR = Path(__file__).resolve().parent.parent` $\rightarrow$ `D:\leaf-diseases-detector-main`.
  - Đường dẫn nạp tệp chính thức: `ROOT_DIR / ".env.local"`.

### 1.2. Trạng thái biến trong `.env.local` hiện tại
- Tệp `.env.local` tồn tại trên đĩa cục bộ.
- Trạng thái biến `GARI_GATEWAY_SECRET`: **`MISSING`** (Đúng như kỳ vọng: người dùng chưa thêm secret thật trước khi hoàn tất bước kiểm định này).
- **Nguyên tắc bảo mật:** Không in, không ghi log, không băm (hash) và không đưa bất kỳ giá trị secret nào ra báo cáo hay nhật ký thực thi.

---

## 2. Import-Order Trace (Truy vết thứ tự nạp mã nguồn)

Đường chạy thực tế khi người dùng kích hoạt worker:

```mermaid
sequenceDiagram
    autonumber
    actor User as Người dùng
    participant Bat as START_GARI.bat
    participant Ps as start_gari_on_demand.ps1
    participant Worker as scripts/run_ai_worker.py
    participant Config as gari_config.py
    participant Trust as gari_trust_boundary.py
    participant Fast as api_server.py (Middleware)

    User->>Bat: Kích hoạt (click đúp)
    Bat->>Ps: cd /d "%~dp0" & chạy ps1
    Ps->>Ps: Set-Location $ProjectRoot (D:\leaf-diseases-detector-main)
    Ps->>Worker: Start-Process python scripts/run_ai_worker.py
    Worker->>Config: import gari_config
    Note over Config: _load_env_file(ROOT_DIR / ".env.local")<br/>Nạp toàn bộ key-value vào os.environ<br/>Bảo lưu OS env precedence
    Config->>Config: Đọc GARI_GATEWAY_SECRET = os.getenv("GARI_GATEWAY_SECRET", "")
    Worker->>Fast: uvicorn.run("api_server:app")
    Fast->>Trust: import gari_trust_boundary
    Trust->>Config: get_gateway_secrets() đọc secret đã nạp
    Fast->>Fast: worker_key_auth_middleware sẵn sàng nhận request
```

**Bằng chứng thứ tự nạp:**  
`_load_env_file()` được thực thi ngay tại dòng 45 của `gari_config.py` trước khi biến `GARI_GATEWAY_SECRET` được đọc ở dòng 85 và trước khi `uvicorn` tải `api_server.py`. Do đó, giá trị từ `.env.local` được đảm bảo hiện diện trong `os.environ` trước khi bất kỳ module con nào truy xuất.

---

## 3. Kết luận về Loader Duplication (Xử lý trùng lặp mã nguồn)

### 3.1. Phân tích hiện trạng trùng lặp
Trước đây, cả `gari_config.py` và `scripts/run_ai_worker.py` đều chứa hàm `_load_env_file` riêng biệt. Việc duy trì hai loader độc lập tiềm ẩn nguy cơ lệch chuẩn (drift) khi cú pháp hoặc logic bảo mật thay đổi.

### 3.2. Giải pháp tối giản một nguồn xử lý chính (Single Source of Truth)
- `gari_config.py` được xác lập là **nguồn nạp cấu hình duy nhất** cho toàn bộ hệ thống.
- Trong `scripts/run_ai_worker.py`: Đã loại bỏ hoàn toàn đoạn mã lặp lại 20 dòng của `_load_env_file`, thay bằng lệnh `import gari_config`.
- **Bảo lưu thứ tự ưu tiên của Hệ điều hành (OS Environment Precedence):**  
  Điều kiện `if key and key not in os.environ:` trong `gari_config._load_env_file()` bảo đảm các biến môi trường do hệ điều hành hoặc shell cung cấp (ví dụ `$env:APP_ENV = "production"`) tuyệt đối không bị giá trị trong tệp `.env.local` ghi đè.
- **Không thêm dependency:** Toàn bộ logic sử dụng thư viện chuẩn của Python (`pathlib`, `os`), không phát sinh phụ thuộc vào `python-dotenv`.

---

## 4. Kết quả kiểm thử hồi quy (Regression Test Results)

Bộ kiểm thử hồi quy độc lập tại `scratch/test_final_secret_loader_closure.py` đã thực thi trên môi trường cô lập với các kết quả cụ thể:

| Mã | Kịch bản kiểm thử (Test Scenario) | Kết quả thực tế | Exit Code | Trạng thái |
|---|---|---|---|---|
| **T1** | Đọc `.env.local` thực tế bằng secret tạm thời | Nạp chính xác cặp key-value vào cấu hình | 0 | **PASS** |
| **T2** | Chạy Python từ thư mục làm việc (CWD) khác root | `ROOT_DIR` xác định đúng tệp cấu hình | 0 | **PASS** |
| **T3** | Kiểm tra thứ tự ưu tiên môi trường hệ thống (OS Precedence) | Biến OS giữ nguyên, không bị tệp ghi đè | 0 | **PASS** |
| **T4** | Kiểm tra secret thiếu hoặc rỗng (Missing / Empty Secret) | Fail-closed, trả về `None`, không quay về fallback | 0 | **PASS** |
| **T5** | Đối soát chữ ký HMAC-SHA256 giữa Node.js và Python | 64 ký tự hex khớp 100% từng byte | 0 | **PASS** |
| **T6** | Xác thực request qua FastAPI Middleware | Header chữ ký hợp lệ được chấp thuận (`VALID`) | 0 | **PASS** |
| **T7** | 10 bài kiểm thử âm bản bắt buộc (Giả mạo, Hết hạn, Replay) | Toàn bộ 10 kịch bản đạt yêu cầu | 0 | **PASS** |

**Tổng kết:** **`7/7 REGRESSION TESTS PASSED (Exit code 0)`**.

---

## 5. Danh sách tệp thay đổi

| Tệp tin | Phạm vi điều chỉnh |
|---|---|
| `gari_config.py` | Bổ sung `_load_env_file()`, tự động nạp `.env.local` và `.env`, bảo lưu OS precedence, khai báo `GARI_GATEWAY_SECRET` và kiểm tra production guard. |
| `scripts/run_ai_worker.py` | Loại bỏ loader trùng lặp, chuẩn hóa việc sử dụng `gari_config` làm Single Source of Truth. |
| `gari_trust_boundary.py` | Loại bỏ hoàn toàn fallback secret, trả `GATEWAY_SECRET_UNCONFIGURED` khi thiếu secret, tích hợp persistent SQLite anti-replay. |
| `api_server.py` | Tích hợp fail-closed tại `worker_key_auth_middleware` khi request mang header Gateway nhưng chữ ký không hợp lệ. |
| `api/[...path].js` | Fail-closed với HTTP 503 nếu `GARI_GATEWAY_SECRET` unconfigured; ký HMAC-SHA256 kèm nonce/timestamp. |
| `frontend2/api/[...path].js` | Mirror đồng bộ của `api/[...path].js`. |
| `frontend2/predict.html` | Khắc phục lỗi hiển thị quota và đồng bộ trạng thái nút "Tiến hành kiểm tra lá". |
| `frontend2/localization.js` | Sửa fallback nhãn tiếng Việt cho bệnh cây trồng. |

---

## 6. Trạng thái Git & Bảo đảm bí mật (Git Hygiene)

- **Trạng thái Git Index:** `git diff --cached` hoàn toàn sạch (0 tệp được stage).
- **Tệp bí mật:** `.env.local` nằm trong `.gitignore` và không bị đưa vào Git tracking.
- **Định dạng mã nguồn:** `git diff --check` trên toàn bộ các tệp sửa đổi đạt **Exit code 0** (không có trailing whitespace trên code mới, không có conflict marker).

---

## 7. Kết luận Gate

### **`VERIFIED`**

Cơ chế nạp `GARI_GATEWAY_SECRET` của hệ thống đã được **chứng minh hoàn tất qua bằng chứng thực nghiệm**:
1. Đã giải quyết triệt để lỗi không đọc `.env.local` trước đây bằng cơ chế chuẩn hóa đơn nguồn trong `gari_config.py`.
2. Bảo toàn tuyệt đối thứ tự ưu tiên của môi trường hệ điều hành và nguyên tắc Fail-Closed.
3. Không ghi nhận bất kỳ rò rỉ secret nào trong mã nguồn, git diff hoặc báo cáo.
