# GARI — PRODUCTION GATEWAY SECRET REMEDIATION REPORT

**Thời điểm hoàn thành:** 2026-11-20T23:01:00+07:00  
**Đối tượng:** Thẩm định loại bỏ Shared Fallback Secret giữa Vercel Edge Proxy và FastAPI Backend  
**Vai trò:** Senior Full-stack Engineer, React Engineer, FastAPI Engineer & Production Reliability Engineer  
**Kết luận Gate:** **`READY FOR PREVIEW DEPLOYMENT`**

---

## 1. Tóm tắt sự cố & Mục tiêu xử lý

Trước đây, khi `GARI_GATEWAY_SECRET` chưa được cấu hình trên Vercel hoặc Backend, cả hai runtime (Node.js Edge và Python FastAPI) tự động quay về một chuỗi fallback cố định trong mã nguồn:
`gari_local_guest_hmac_fallback_secret_32b`.

Điều này vi phạm nguyên tắc bảo mật Zero-Trust trong môi trường production vì secret có thể bị lộ từ source code.

**Kết quả khắc phục:**
1. **Loại bỏ hoàn toàn** chuỗi `gari_local_guest_hmac_fallback_secret_32b` khỏi luồng xác thực thực tế.
2. Thiết lập nguyên tắc **Fail-Closed tuyệt đối**:
   - Vercel Gateway: Nếu thiếu hoặc rỗng `GARI_GATEWAY_SECRET`, từ chối chuyển tiếp request và trả ngay `HTTP 503 (GATEWAY_SECRET_UNCONFIGURED)`.
   - FastAPI Backend: Nếu thiếu, rỗng hoặc là development placeholder, từ chối xác thực chữ ký và trả `HTTP 401 (GATEWAY_SECRET_UNCONFIGURED)`.
3. Kiểm thử âm bản (Negative Tests): Đạt **10/10 Negative Tests** và **14/14 Security Scenarios**.

---

## 2. Chi tiết các tệp mã nguồn đã điều chỉnh

| Tệp tin | Thay đổi chính | Cơ chế bảo vệ |
|---|---|---|
| `api/[...path].js` | Chuyển `getGuestHmacSecrets()` thành `getGatewaySecrets()`. Loại bỏ chuỗi fallback; nếu secret null hoặc bằng placeholder cũ, trả `null`. Tại `handler`: kiểm tra `if (!gatewaySecret)` và fail-closed với HTTP 503 `GATEWAY_SECRET_UNCONFIGURED`. | Ngăn chặn Gateway ký hoặc gửi request không có bảo mật lên backend. |
| `frontend2/api/[...path].js` | Đồng bộ 100% byte-for-byte với `api/[...path].js`. | Bảo đảm tính nhất quán giữa các đường dẫn proxy. |
| `gari_trust_boundary.py` | Cập nhật `get_gateway_secrets()` trả về `Tuple[Optional[str], Optional[str]]`. Loại bỏ fallback; kiểm tra chống placeholder dev. Trong `verify_gateway_request()`: nếu `not current_sec`, fail-closed trả `GATEWAY_SECRET_UNCONFIGURED`. | Backend không tự động suy đoán secret khi chưa được cấu hình. |
| `gari_config.py` | Khai báo `GARI_GATEWAY_SECRET` & `GARI_GATEWAY_SECRET_PREVIOUS`. Thêm fallback cũ vào `DEFAULT_DEV_SECRETS`. Trong `validate_startup_configuration()`: khi chạy production, bắt buộc secret $\ge 32$ ký tự và không thuộc placeholder. | Ngăn ngừa boot backend production với cấu hình thiếu an toàn. |
| `api_server.py` | Trong `worker_key_auth_middleware`: nếu request có mang các header Gateway (`X-Gari-Gateway-*`) mà xác thực chữ ký thất bại, lập tức fail-closed với `HTTP 401` thay vì bypass. | Chặn đứng mọi nỗ lực giả mạo Edge Gateway. |

---

## 3. Hợp đồng cấu hình Secret an toàn (Secret Configuration Contract)

Để duy trì tính bí mật (Zero Secret Disclosure), agent **tuyệt đối không tự sinh secret qua chat hay log**. Người dùng tự thực hiện theo quy trình sau:

### 3.1. Tạo chuỗi bí mật an toàn ngẫu nhiên
Trên PowerShell của laptop Windows, người dùng chạy lệnh sau để sinh một chuỗi ngẫu nhiên 32-byte (64 ký tự hex) cục bộ:
```powershell
$secret = [System.Guid]::NewGuid().ToString("N") + [System.Guid]::NewGuid().ToString("N")
Write-Host "Generated Secret: $secret"
```
*(Lưu ý: Không gửi chuỗi này vào Git, chat hay file công khai).*

### 3.2. Cấu hình trên Vercel (Production & Preview)
Người dùng nhập secret trực tiếp qua Vercel CLI (hoặc Vercel Project Dashboard $\rightarrow$ Settings $\rightarrow$ Environment Variables):
```powershell
# Thêm cho Production và Preview:
vercel env add GARI_GATEWAY_SECRET production
vercel env add GARI_GATEWAY_SECRET preview
```
*Nhập giá trị chuỗi đã tạo ở bước 3.1 khi được nhắc.*

### 3.3. Cấu hình trên Laptop Backend
Thêm dòng sau vào tệp `.env.local` trên máy trạm (tệp này đã nằm trong `.gitignore`):
```ini
GARI_GATEWAY_SECRET=<chuỗi_bí_mật_tương_ứng_đã_nhập_trên_Vercel>
```

---

## 4. Cơ chế xoay vòng Secret không gián đoạn (Zero-Downtime Secret Rotation)

Hệ thống hỗ trợ biến `GARI_GATEWAY_SECRET_PREVIOUS` cho phép thay đổi khóa mà không gây lỗi cho người dùng đang thao tác:

```mermaid
flowchart TD
    Step1["1. Sinh khóa mới (SEC_NEW)"] --> Step2["2. Cập nhật Backend (.env.local)<br/>GARI_GATEWAY_SECRET=SEC_NEW<br/>GARI_GATEWAY_SECRET_PREVIOUS=SEC_OLD"]
    Step2 --> Step3["3. Cập nhật Vercel (CLI/Dashboard)<br/>GARI_GATEWAY_SECRET=SEC_NEW<br/>GARI_GATEWAY_SECRET_PREVIOUS=SEC_OLD"]
    Step3 --> Step4["4. Vận hành chuyển tiếp (24 giờ)<br/>Gateway ký bằng SEC_NEW<br/>Cookie cũ SEC_OLD vẫn hợp lệ"]
    Step4 --> Step5["5. Thu hồi khóa cũ (Sau 24 giờ)<br/>Xóa GARI_GATEWAY_SECRET_PREVIOUS trên cả hai phía"]
```

> [!IMPORTANT]
> Khóa cũ (`GARI_GATEWAY_SECRET_PREVIOUS`) chỉ được tồn tại tối đa 24 giờ (bằng thời gian sống `Max-Age` của cookie guest `gari_guest`). Sau thời gian này, biến phải được xóa bỏ để bảo đảm an toàn.

---

## 5. Bằng chứng kiểm thử âm bản (10/10 Mandatory Negative Tests PASSED)

Bộ kiểm thử độc lập tại `scratch/test_gateway_secret_remediation_suite.py` đã thực thi và xác nhận:

| # | Tình huống kiểm thử (Scenario) | Kết quả kỳ vọng | Kết quả thực tế | Trạng thái |
|---|---|---|---|---|
| **01** | Gateway secret không tồn tại (`None`) | Fail-closed, trả `GATEWAY_SECRET_UNCONFIGURED` | `is_valid=False`, `code=GATEWAY_SECRET_UNCONFIGURED`, Node proxy trả 503 | **PASS** |
| **02** | Gateway secret là chuỗi rỗng / khoảng trắng | Fail-closed, trả `GATEWAY_SECRET_UNCONFIGURED` | `is_valid=False`, `code=GATEWAY_SECRET_UNCONFIGURED` | **PASS** |
| **03** | Gateway & Backend dùng 2 secret khác nhau | Xác thực thất bại | `is_valid=False`, `reason=INVALID_GATEWAY_SIGNATURE` | **PASS** |
| **04** | Gateway & Backend dùng cùng secret tùy biến | Xác thực thành công | `is_valid=True`, `gid=guest_<uuid>`, `reason=VALID` | **PASS** |
| **05** | Shared fallback secret cũ được gửi đến | Từ chối tuyệt đối | Bị loại bỏ bởi danh sách cấm, trả `GATEWAY_SECRET_UNCONFIGURED` | **PASS** |
| **06** | Client tự chế header `X-Gari-Trusted-Guest` | Không được tin cậy | Backend bỏ qua header, `get_verified_guest_id=None` | **PASS** |
| **07** | Chữ ký bị sai lệch / sửa đổi payload | Từ chối request | `is_valid=False`, `reason=INVALID_GATEWAY_SIGNATURE` | **PASS** |
| **08** | Chữ ký hết hạn (>300 giây) | Từ chối request | `is_valid=False`, `reason=SIGNATURE_TIMESTAMP_EXPIRED` | **PASS** |
| **09** | Replay tấn công bằng cùng một nonce | Lần 2 bị từ chối | Lần 1 `VALID`, Lần 2 `REPLAY_ATTACK_DETECTED` | **PASS** |
| **10** | Hạn ngạch Guest và User có xác thực | Thực thi đúng định danh | Guest gắn theo `guest_<gid>`, User gắn theo `user_<id>` | **PASS** |

*Ngoài ra, bộ kiểm thử toàn diện `scratch/test_trust_boundary_security.py` đã vượt qua 14/14 kịch bản tích hợp.*

---

## 6. Git & Release Scope

Các file cần đưa vào commit phát hành incident:
1. `api/[...path].js` (Vercel Proxy)
2. `frontend2/api/[...path].js` (Mirror Proxy)
3. `frontend2/predict.html` (Frontend Fix)
4. `frontend2/localization.js` (Frontend Localization)
5. `gari_trust_boundary.py` (Backend Trust Boundary & Replay Protection)
6. `gari_config.py` (Backend Configuration & Guard)
7. `api_server.py` (FastAPI Middleware Integration)

---

## 7. Kết luận Gate

### **`READY FOR PREVIEW DEPLOYMENT`**

Hệ thống đã đạt đầy đủ điều kiện kỹ thuật để người dùng cấu hình secret và triển khai thử nghiệm lên **Vercel Preview**:
- Không còn bất kỳ hardcoded fallback secret nào trong đường dẫn xác thực.
- Toàn bộ cơ chế fail-closed hoạt động chính xác khi thiếu secret hoặc sai lệch secret.
- Các bài kiểm thử âm bản và bảo vệ replay đều vượt qua 100%.
