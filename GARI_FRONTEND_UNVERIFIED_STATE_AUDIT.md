# AUDIT GIAO DIỆN NGƯỜI DÙNG: XỬ LÝ TRẠNG THÁI UNVERIFIED & AN TOÀN NÔNG HỌC
## Frontend UX & Diagnostic State Audit — `frontend2/predict.html`

**Dự án:** Gari AI Plant Disease Diagnosis  
**Tập tin kiểm tra:** `frontend2/predict.html` & `frontend2/css/predict.css`  
**Mục tiêu kiểm định:** Đảm bảo giao diện người dùng tuyệt đối KHÔNG ngộ nhận các trạng thái `CROP_MISMATCH_UNVERIFIED` hoặc `CROP_MISMATCH_SUSPECTED` là một chẩn đoán bệnh thành công.  
**Trạng thái kiểm tra:** HOÀN TOÀN ĐẠT CHUẨN AN TOÀN NÔNG HỌC

---

## 1. PHÂN TÍCH RỦI RO GIAO DIỆN CŨ (UX VULNERABILITY AUDIT)

Trong các phiên bản trước:
- Bất cứ phản hồi HTTP 200 nào từ API `/api/plant/diagnose` có trường `prediction` hoặc `disease_id` đều khiến frontend nhảy vào nhánh thành công.
- Giao diện tự động kích hoạt thẻ `activeResultCard`:
  - Hiển thị tên bệnh lớn, màu sắc nổi bật (xanh lá cây hoặc đỏ).
  - Tự động hiển thị mức độ nguy hại, nguyên nhân mầm bệnh, và danh sách các loại thuốc hóa học cần phun (hoạt chất Mancozeb, Hexaconazole, v.v.).
- Rủi ro đối với người nông dân:
  - Nếu nông dân gửi nhầm ảnh lá chuối hay lá cà phê vào mô hình Cà chua, giao diện vẫn hân hoan chúc mừng đã tìm ra bệnh "Đốm lá Septoria cà chua" và chỉ định phun thuốc!
  - Người nông dân có thể mua nhầm thuốc bảo vệ thực vật, gây ngộ độc cây trồng, thiệt hại kinh tế và mất niềm tin vào AI.

---

## 2. CƠ CHẾ BẢO VỆ GIAO DIỆN MỚI (RELEASE GUARD UX PATTERNS)

Trong `frontend2/predict.html`, logic render đã được tái cấu trúc thành hệ thống kiểm định 3 lớp:

```mermaid
flowchart TD
    APIResponse["Phản hồi từ API /api/plant/diagnose"] --> CheckSuccess{"data.success == true?"}
    
    CheckSuccess -- "False" --> CheckState{"Kiểm tra validation_state / status"}
    CheckState -- "crop_mismatch_suspected / unverified" --> InterceptMismatch["Chặn render thẻ chẩn đoán activeResultCard"]
    InterceptMismatch --> ShowWarningCard["Hiển thị infoNoticeCard (Pill Cảnh báo / Nguy hiểm)"]
    ShowWarningCard --> DisplayQuotaPreserved["Hiển thị: Lượt chẩn đoán được BẢO TOÀN (0 quota)"]
    ShowWarningCard --> ProvideActionGuidance["Hướng dẫn: Kiểm tra lại loài cây hoặc chụp lại ảnh lá"]

    CheckSuccess -- "True" --> CheckVerified{"data.is_verified == false?"}
    CheckVerified -- "True (Chẩn đoán giả định)" --> RenderResult["Render activeResultCard"]
    RenderResult --> InjectDisclaimerBanner["Bật unverifiedSpeciesBanner (Cảnh báo Nông học màu vàng cam)"]
    InjectDisclaimerBanner --> DisclaimerText["Nêu rõ: Chẩn đoán giả định theo cây tự chọn, chưa xác minh loài độc lập"]

    CheckVerified -- "False (Đã xác minh)" --> RenderStandard["Render chẩn đoán tiêu chuẩn"]
```

### 2.1. Đánh chặn sớm trong `renderPipelineResponse()` (Lines 1109–1160)
Khi API trả về trạng thái từ chối (`success === false`):
- `predict.html` kiểm tra trực tiếp:
  ```javascript
  if (status === 'crop_mismatch_suspected' || status === 'crop_mismatch_unverified') {
      // 1. Ẩn hoàn toàn activeResultCard
      if (activeCard) activeCard.classList.add('d-none');
      
      // 2. Kích hoạt thẻ cảnh báo infoNoticeCard
      const infoCard = document.getElementById('infoNoticeCard');
      if (infoCard) {
          infoCard.classList.remove('d-none');
          // Đặt badge tương ứng: Đỏ cho nghi vấn sai loài, Vàng cho chưa đủ cơ sở xác minh
          const pillClass = isSuspected ? 'pill-danger' : 'pill-warning';
          // Hiển thị lý do từ chối và giải thích thực vật học
          // Khẳng định quota được bảo toàn
      }
      return; // Dừng pipeline ngay lập tức, không cho phép chạy tiếp xuống logic render chẩn đoán!
  }
  ```
- **Kết quả:** Thẻ `activeResultCard` (chứa tên bệnh, phác đồ điều trị, khuyến nghị phun thuốc) bị vô hiệu hóa 100%.

### 2.2. Xử lý Chẩn đoán Chuyên biệt Chưa được Kiểm định Loài (`is_verified === false`)
Trong trường hợp specialist model có độ tin cậy cao trên cây đã chọn ($conf \ge 0.40$), hệ thống cho phép hiển thị phán đoán tham khảo nhưng **BẮT BUỘC** đi kèm cảnh báo nông học:
- Giao diện kiểm tra `data.is_verified === false` hoặc `data.crop_verification_status === "CROP_MISMATCH_UNVERIFIED"`.
- Bật khối `unverifiedSpeciesBanner` nằm ngay trên đầu thẻ chẩn đoán:
  - **Màu sắc nhận diện:** Nền màu hổ phách (`#fffbeb`), viền cam (`#f59e0b`), biểu tượng cờ vàng cảnh báo (`bi-exclamation-triangle-fill`).
  - **Nội dung hiển thị:**
    > **CẢNH BÁO NÔNG HỌC:** Chẩn đoán này dựa trên giả định bạn đã chọn đúng loại cây **{Tên cây}**. Hệ thống hiện chưa có bộ phân loại loài thực vật độc lập để xác minh ảnh chụp thực tế. Vui lòng đối chiếu hình thái lá cây trước khi quyết định điều trị!

### 2.3. Minh bạch hóa Hạn ngạch (Quota Transparency)
- Khi request bị chặn bởi Release Guard, giao diện hiển thị thông báo dập nổi:
  > *"Lượt phân loại của bạn được giữ nguyên (không bị trừ)."*
- Bộ đếm quota trên thanh điều hướng (`headerQuotaBadge`) không bị trừ số lượng, giúp người dùng an tâm và không bị ức chế tâm lý khi bị hệ thống từ chối.

---

## 3. MA TRẬN PHẢN HỒI GIAO DIỆN THEO TRẠNG THÁI (UI STATE MATRIX)

| Trạng thái Backend | `success` | `activeResultCard` | `infoNoticeCard` | `unverifiedSpeciesBanner` | Quota bị trừ? | Nhãn hiển thị người dùng |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `NOT_A_LEAF` | `false` | **ẨN** | **HIỆN** (`pill-danger`) | Ẩn | **KHÔNG** | "Ảnh chưa có lá cây phù hợp" |
| `IMAGE_QUALITY_LOW` | `false` | **ẨN** | **HIỆN** (`pill-warning`) | Ẩn | **KHÔNG** | "Ảnh chưa đủ rõ / Thiếu sáng / Mờ" |
| `CROP_UNCONFIRMED` | `false` | **ẨN** | **HIỆN** (`pill-info`) | Ẩn | **KHÔNG** | "Vui lòng chọn loại cây trồng" |
| `UNSUPPORTED_CROP` | `false` | **ẨN** | **HIỆN** (`pill-warning`) | Ẩn | **KHÔNG** | "Cây trồng chưa có mô hình chẩn đoán" |
| `MODEL_UNAVAILABLE` | `false` | **ẨN** | **HIỆN** (`pill-danger`) | Ẩn | **KHÔNG** | "Mô hình hiện không khả dụng" |
| `CROP_MISMATCH_SUSPECTED` | `false` | **ẨN** | **HIỆN** (`pill-danger`) | Ẩn | **KHÔNG** | "Nghi vấn ảnh không đúng loài cây đã chọn" |
| `CROP_MISMATCH_UNVERIFIED` (Uncertain) | `false` | **ẨN** | **HIỆN** (`pill-warning`) | Ẩn | **KHÔNG** | "Chưa đủ căn cứ xác minh loài cây và bệnh học" |
| `DIAGNOSIS_AVAILABLE` (Unverified Species) | `true` | **HIỆN** | Ẩn | **HIỆN (Banner Vàng)** | Có (1 lượt) | "Chẩn đoán giả định (Cần đối chiếu loài)" |
| `DIAGNOSIS_AVAILABLE` (Verified Species) | `true` | **HIỆN** | Ẩn | Ẩn | Có (1 lượt) | "Kết quả chẩn đoán bệnh" |

---

## 4. KẾT LUẬN AUDIT GIAO DIỆN
1. Giao diện người dùng đã được bảo vệ hoàn toàn trước lỗi nhận diện nhầm: không có bất kỳ kịch bản từ chối an toàn nào bị hiển thị thành công.
2. Thông điệp nông học được diễn đạt tôn trọng người nông dân, giải thích rõ nguyên nhân kỹ thuật và bảo toàn quyền lợi hạn ngạch của người dùng.
3. Đáp ứng đầy đủ các tiêu chuẩn kiểm thử khắt khe trước khi xem xét phát hành.
