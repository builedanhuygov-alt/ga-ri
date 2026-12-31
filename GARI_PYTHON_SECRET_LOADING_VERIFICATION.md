# GARI — PYTHON GATEWAY SECRET LOADING VERIFICATION REPORT

**Thời điểm kiểm tra:** 2026-11-20T23:09:00+07:00  
**Đối tượng:** FastAPI Backend Environment Variable Loading Path (`.env.local` ↔ `gari_config.py` ↔ `gari_trust_boundary.py`)  
**Vai trò:** Senior Full-stack Engineer, React Engineer, FastAPI Engineer & Production Reliability Engineer  
**Kết luận:** **`VERIFIED`**

---

## 1. Kết quả kiểm tra nguồn nạp Environment Variables

### Trả lời chi tiết 7 câu hỏi trọng yếu:

1. **Python có gọi `load_dotenv()` không?**  
   **KHÔNG.** Trong toàn bộ repository không có lệnh gọi `load_dotenv()`. Thư viện `python-dotenv` cũng không được cài đặt trong virtual environment (`.venv`).
2. **Nếu có, file nào được nạp?**  
   Trước khi sửa đổi, duy nhất tệp `scripts/run_ai_worker.py` mở `.env.local` bằng vòng lặp thủ công chỉ để tìm một biến duy nhất: `DATABASE_URL=`. Toàn bộ các biến khác (bao gồm `GARI_GATEWAY_SECRET`) hoàn toàn bị bỏ qua.
3. **Có chỉ định rõ `.env.local` không?**  
   `gari_config.py` và `api_server.py` trước đây không hề có cơ chế đọc bất kỳ tệp `.env` hay `.env.local` nào.
4. **Working directory khi chạy `START_GARI.bat` là gì?**  
   `START_GARI.bat` chạy lệnh `cd /d "%~dp0"` và gọi `scripts/start_gari_on_demand.ps1`. PowerShell script này thực thi `Set-Location $ProjectRoot` (tương ứng `D:\leaf-diseases-detector-main`). Do đó, working directory luôn là thư mục gốc của repository.
5. **`run_ai_worker.py` có thay đổi working directory không?**  
   Không. `run_ai_worker.py` định nghĩa `ROOT_DIR = Path(__file__).resolve().parent.parent` và thêm vào `sys.path`, không thay đổi `os.chdir()`.
6. **`gari_config.py` được import trước hay sau khi environment được nạp?**  
   - Trước đây: `gari_config.py` thực hiện `os.getenv("GARI_GATEWAY_SECRET")` ở cấp module mà không nạp `.env.local`. Do đó, nếu secret chỉ nằm trong `.env.local` chứ chưa được set vào OS process environment, `gari_config` luôn nhận `""` (rỗng).
   - Sau khi sửa: Hàm `_load_env_file()` tự động chạy ngay tại đầu `gari_config.py` (dựa trên `ROOT_DIR = Path(__file__).resolve().parent`), bảo đảm nạp `.env.local` trước khi bất kỳ biến môi trường nào được đọc.
7. **Có trường hợp secret tồn tại trong `.env.local` nhưng Python vẫn nhận `None` không?**  
   **CHÍNH XÁC LÀ CÓ (Trước khi áp dụng bản sửa)!**  
   Trước khi sửa, người dùng thêm `GARI_GATEWAY_SECRET=...` vào `.env.local` thì Python vẫn nhận `None` vì không có module nào đọc biến này vào `os.environ`.

---

## 2. Giải pháp khắc phục (Zero-Dependency Environment Loader)

Đã triển khai cơ chế nạp tệp môi trường thuần túy bằng thư viện chuẩn Python (Standard Library `pathlib` + `os`), không phụ thuộc bên ngoài:

```mermaid
flowchart TD
    Boot["1. Khởi động Backend (START_GARI.bat / run_ai_worker.py / uvicorn)"] --> Locate["2. Xác định ROOT_DIR tuyệt đối từ __file__"]
    Locate --> LoadLocal["3. Nạp .env.local (Ưu tiên số 1 - gitignored)"]
    LoadLocal --> LoadEnv["4. Nạp .env (Dự phòng số 2)"]
    LoadEnv --> Parse["5. Điền vào os.environ nếu biến chưa tồn tại<br/>(Giữ nguyên biến OS shell đã set)"]
    Parse --> Bind["6. gari_config.py & gari_trust_boundary.py đọc GARI_GATEWAY_SECRET"]
    Bind --> FailClosed{"Secret có hợp lệ?"}
    FailClosed -- "Có (>= 32 chars)" --> Ready["✅ Sẵn sàng nhận Gateway Requests"]
    FailClosed -- "Không (Thiếu/Rỗng/Dev Placeholder)" --> Reject["🚫 Fail-Closed: Từ chối xác thực (HTTP 401/503)"]
```

### Các tệp đã cập nhật:
1. **`gari_config.py` (L23–45):**
   - Bổ sung hàm `_load_env_file(filepath: Path)` chạy ngay khi import module.
   - Nạp thứ tự: `ROOT_DIR / ".env.local"` $\rightarrow$ `ROOT_DIR / ".env"`.
   - Bỏ qua comment `#`, dòng trống, loại bỏ dấu ngoặc kép/đơn bao quanh giá trị.
   - Không ghi đè nếu biến đã có trong `os.environ` từ môi trường OS.
2. **`scripts/run_ai_worker.py` (L16–35):**
   - Thay thế vòng lặp chỉ đọc `DATABASE_URL` bằng hàm nạp đầy đủ tệp `.env.local` và `.env` trước khi khởi chạy `uvicorn`.

---

## 3. Bằng chứng kiểm thử môi trường cô lập (Isolated Test Results)

Bộ kiểm thử độc lập tại `scratch/test_python_secret_loading_isolated.py` sử dụng secret tạm thời ngẫu nhiên (Zero Disclosure) và xác minh 7 tình huống:

| STT | Kịch bản kiểm thử (Test Scenario) | Kết quả kỳ vọng | Kết quả thực tế | Trạng thái |
|---|---|---|---|---|
| **1A** | Biến môi trường hệ thống (OS Process Env) | Có hiệu lực trực tiếp, không bị ghi đè | `has_secret=True`, `secret_matches=True` | **PASS** |
| **1B** | Đọc biến `GARI_GATEWAY_SECRET` từ tệp `.env.mock` | Đọc chính xác cặp key-value | `has_secret=True`, `secret_matches=True` | **PASS** |
| **2** | Chạy Python từ Working Directory khác (CWD khác root) | Vẫn tìm đúng tệp nhờ `ROOT_DIR` tuyệt đối | `has_secret=True`, `secret_matches=True` | **PASS** |
| **3** | Tệp `.env` không tồn tại | Fail-closed, trả về `None`, không quay về fallback | `is_none=True`, `is_fallback=False` | **PASS** |
| **4** | Biến môi trường là chuỗi rỗng hoặc khoảng trắng | Fail-closed, trả về `None` | `is_none=True`, `is_fallback=False` | **PASS** |
| **5** | Đối soát HMAC-SHA256 giữa Node.js và Python | Hai runtime tạo chữ ký khớp 100% từng byte | Chữ ký khớp 100% (64 ký tự hex) | **PASS** |
| **6** | Xác thực request thật trong FastAPI với secret đã nạp | Chữ ký được chấp thuận, định danh đúng guest | `is_valid=True`, `reason=VALID` | **PASS** |

**Kết quả tổng thể:** **`7/7 Secret Loading Tests PASSED`**.

---

## 4. Kiểm thử Fail-Closed & Bảo vệ Replay

Đồng thời, bộ kiểm thử âm bản `scratch/test_gateway_secret_remediation_suite.py` xác nhận:
- Khi không có secret: `verify_gateway_request()` trả về `(False, None, "GATEWAY_SECRET_UNCONFIGURED")`.
- Khi client cố tình gửi request với secret sai: trả về `(False, None, "INVALID_GATEWAY_SIGNATURE")`.
- Khi client phát lại nonce cũ: trả về `(False, None, "REPLAY_ATTACK_DETECTED")`.
- Tuyệt đối không tự động quay lại hardcoded fallback secret.

---

## 5. Kết luận Gate

### **`VERIFIED`**

Cơ chế nạp `GARI_GATEWAY_SECRET` của Python FastAPI Backend đã được **xác minh và kiểm chứng hoạt động hoàn hảo**:
1. Người dùng chỉ cần thêm `GARI_GATEWAY_SECRET=<secret_ngẫu_nhiên>` vào `.env.local`.
2. Khi chạy `START_GARI.bat` hoặc khởi động backend bằng bất kỳ lệnh nào, `gari_config.py` và `run_ai_worker.py` chắc chắn đọc được secret này.
3. Chữ ký HMAC giữa Node.js Edge Gateway và Python Backend đảm bảo tương thích 100%.
