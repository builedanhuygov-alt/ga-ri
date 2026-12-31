# ĐÁNH GIÁ MỨC ĐỘ SẴN SÀNG MERGE NHÁNH `feature/crop-scope-gate`
## Branch Merge Readiness & Agricultural Safety Assessment

**Dự án:** Gari — AI Plant Disease Diagnosis  
**Workspace:** `D:\leaf-diseases-detector-main`  
**Nhánh nguồn:** `feature/crop-scope-gate`  
**Nhánh đích:** `main` (hoặc `production`)  
**Ngày đánh giá:** 21/11/2026  
**Ngân sách sử dụng:** Đúng 0 VND  
**Tác động Production:** Hoàn toàn bảo vệ (Chưa merge, chưa deploy Vercel, chưa ghi Neon DB)

---

## 1. KẾT LUẬN CUỐI CÙNG VỀ MỨC ĐỘ SẴN SÀNG (FINAL VERDICT)

### **KẾT LUẬN:** `PASS WITH LIMITATIONS` (ĐẠT YÊU CẦU CÓ ĐIỀU KIỆN / GIỚI HẠN)

> [!IMPORTANT]
> **TẠI SAO KHÔNG PHẢI LÀ PASS TUYỆT ĐỐI (UNCONDITIONAL PASS)?**  
> Hệ thống Gari hiện **chưa có một bộ phân loại loài thực vật tổng quát độc lập (General Multi-Species Botanical Classifier)** được huấn luyện và đánh giá thực nghiệm cho toàn bộ các loài cây trồng nhiệt đới ngoài PlantVillage (như Cà phê, Hồ tiêu, Lúa, Sầu riêng).  
> 
> Giải pháp Release Guard đã giải quyết dứt điểm các kịch bản hoán đổi nguy hiểm đã biết (Coffee $\leftrightarrow$ Tomato, Tomato $\leftrightarrow$ Pepper, Rice $\leftrightarrow$ Maize, Potato $\leftrightarrow$ Coffee, Sensor noise) thông qua bộ lọc Model tong và hàng rào từ chối an toàn (`CROP_MISMATCH_UNVERIFIED`).  
> 
> Tuy nhiên, về mặt nguyên lý học máy, đối với các mô hình chuyên biệt là closed-set classifier (ConvNeXt), **vẫn tồn tại các góc mù ngoài phân phối (OOD blindspots)** khi người dùng cố ý gửi ảnh lá của các loài cây nhiệt đới lạ không nằm trong 38 lớp của PlantVillage. Do đó, hệ thống chỉ đạt mức an toàn khi duy trì nghiêm ngặt cơ chế từ chối an toàn và thông điệp cảnh báo nông học trên giao diện.

---

## 2. BẢNG CHECKLIST KIỂM ĐỊNH MERGE BLOCKERS

| Hạng mục Kiểm tra | Trạng thái Trước Audit | Trạng thái Hiện tại | Kết quả Kiểm tra | Ghi chú Kỹ thuật |
| :--- | :--- | :--- | :--- | :--- |
| **Bảo vệ Production & Ngân sách** | 0 VND | 0 VND | **PASS** | Không deploy Vercel, không sửa db Neon, không tốn chi phí |
| **CT-01: Coffee $\rightarrow$ Tomato** | Chấp nhận sai (69.52%) | Bị chặn (`CROP_MISMATCH_SUSPECTED`) | **PASS** | Model tong phát hiện Potato (98.37%), tomato chỉ 0.44% |
| **CT-04: Tomato $\rightarrow$ Black Pepper** | Chấp nhận sai (70.80%) | Bị chặn (`CROP_MISMATCH_SUSPECTED`) | **PASS** | Model tong phát hiện Tomato (98.65%), ngắt gate trước specialist |
| **CT-03: Potato $\rightarrow$ Coffee** | Nguy cơ gán sai bệnh | Bị chặn (`CROP_MISMATCH_UNVERIFIED`) | **PASS** | Post-inference uncertainty guard chặn khi conf = 33.29% < 40% |
| **CT-02: Rice $\rightarrow$ Maize** | Nguy cơ gán sai bệnh | Bị chặn (`CROP_MISMATCH_UNVERIFIED`) | **PASS** | Hình thái hẹp / OOD gate chặn, zero quota deducted |
| **Thất thoát Quota (Quota Leakage)** | Bị trừ 1 lượt dù chẩn đoán sai | 0 lượt trừ trên mọi lỗi (`quota_deducted: False`) | **PASS** | Đã xác minh trên SQLite `user_quotas.used_count == 0` |
| **Chống lặp request (Idempotency)** | Chưa kiểm tra khi từ chối | HIT Cache trả về 0 quota trong 25ms | **PASS** | TC-26 xác minh thành công trên FastAPI TestClient |
| **Tấn công từ khóa nhập nhằng** | `"pepper"` nhận diện tùy tiện | Chặn bắt buộc làm rõ (`CROP_UNCONFIRMED`) | **PASS** | Yêu cầu chọn cụ thể: black_pepper, bell_pepper, chili |
| **Nhiễu cảm biến / Ảnh rác** | Nhận diện thành lá cây | Bị chặn tại Leaf Gate (`IMAGE_QUALITY_LOW`) | **PASS** | Bổ sung kiểm tra $Var(Lap) > 15000$ chặn nhiễu ngẫu nhiên |
| **Giao diện Frontend** | Hiển thị thẻ bệnh chúc mừng | Ẩn `activeResultCard`, hiện `infoNoticeCard` | **PASS** | Banner cảnh báo hổ phách `unverifiedSpeciesBanner` khi unverified |
| **Bộ test tự động (Test Suite)** | 15 test ban đầu | 26/26 tests PASS (100%) | **PASS** | Chạy toàn bộ suite thành công trong 52.8s trên CPU |

---

## 3. CÁC GÓC MÙ CÒN LẠI (REMAINING EDGE CASES & OOD RISKS)

Người bảo trì (Maintainers) cần nắm rõ các trường hợp biên còn lại mà mô hình specialist ConvNeXt vẫn có thể tiếp nhận ảnh lá cây lạ:

1. **Lá cây nhiệt đới lạ có hình thái tương đồng với Cà phê hoặc Hồ tiêu:**
   - *Ví dụ:* Lá Bơ, lá Chè xanh (Trà), hoặc lá Dổi/Mắc ca nếu người dùng chọn cây "Cà phê".
   - *Nguyên nhân:* Các loài cây này không có trong 38 lớp của `Model tong` (PlantVillage), và có dạng phiến lá rộng tương tự cà phê ($aspect\_ratio \in [1.5, 3.0]$).
   - *Hành vi hiện tại:* Hệ thống sẽ nạp mô hình Coffee (ConvNeXt-Small). Nếu trên lá chè/bơ có đốm nấm ngẫu nhiên kích hoạt filter vết bệnh với độ tin cậy $\ge 40\%$, mô hình sẽ đưa ra kết luận bệnh cà phê đi kèm cờ `is_verified: False` và banner cảnh báo màu vàng cam trên giao diện.
2. **Lá của các giống cây họ bầu bí / cỏ dại mọc sát gốc cây trồng:**
   - Nếu nông dân chụp ảnh cận cảnh một chiếc lá cỏ dại/dây leo bám quanh thân cây hồ tiêu nhưng chọn "Hồ tiêu", hệ thống có thể coi đó là lá hồ tiêu nếu màu sắc và hình thái đạt chuẩn lá rộng.
3. **Ảnh lá chụp quá sát vết bệnh (Extreme Macro / Microscopic Lesion):**
   - Khi ảnh chụp zoom 10x sát vào mô sẹo vết đốm hoại tử, hình thái tổng thể của phiến lá bị mất. Cả `Model tong` lẫn bộ lọc hình thái học đều chỉ nhìn thấy mô tế bào nâu/vàng.

---

## 4. HƯỚNG DẪN VẬN HÀNH DÀNH CHO MAINTAINERS (OPERATIONAL RUNBOOK)

### 4.1. Cách chạy kiểm thử toàn bộ hệ thống
Trên máy trạm phát triển hoặc môi trường CI (yêu cầu Python virtual environment với PyTorch CPU và Pillow):
```bash
# Kích hoạt môi trường ảo
.venv\Scripts\activate

# Chạy toàn bộ 26 test cases
python scratch/run_crop_scope_tests.py
```
*Kỳ vọng:* Output kết thúc với dòng chữ:
`TOTAL: 26 | PASSED: 26 | FAILED: 0` (Mã thoát 0).

### 4.2. Cách kiểm tra tính toàn vẹn quota trên SQLite cục bộ
```bash
python -c "
import gari_quota
print('Status test client:', gari_quota.get_quota_status('guest_testclient'))
"
```

### 4.3. Nguyên tắc trước khi Merge vào Production
1. **Tuyệt đối không gỡ bỏ cờ `is_verified: False`:** Cho đến khi Gari phát triển được một backbone phân loại loài thực vật độc lập (như Bio-CLIP hoặc MobileNetV4-Botanical) có F1-score $> 95\%$ trên dữ liệu nông trường Việt Nam.
2. **Bảo toàn quy tắc 0 quota trên thất bại:** Mọi sửa đổi backend trong tương lai phải kế thừa hợp đồng `quota_deducted: False` trên tất cả các nhánh từ chối.
3. **Kiểm tra giao diện trước khi build bundle:** Luôn xác nhận rằng `frontend2/predict.html` không bao giờ bật `activeResultCard` khi `data.success === false`.
