# KIẾN TRÚC AN TOÀN CHẨN ĐOÁN VÀ CROP SCOPE GATE — GARI DIAGNOSTIC SAFETY ARCHITECTURE

> **Dự án:** Gari — AI Plant Disease Diagnosis  
> **Workspace:** `D:\leaf-diseases-detector-main`  
> **Chế độ:** STRICTLY DESIGN & ARCHITECTURE SPECIFICATION  
> **Ngân sách:** Exactly 0 VND  
> **Phiên bản tài liệu:** 1.0 (Production Blueprint)

---

## 1. NGUYÊN TẮC THIẾT KẾ CỐT LÕI (CORE PRINCIPLES)

1. **Safety-First Principle (An toàn nông nghiệp là trên hết):**  
   Thà từ chối chẩn đoán và hướng dẫn nông dân chụp lại (`DIAGNOSIS_UNCERTAIN` / `CROP_UNCONFIRMED`) còn hơn đưa ra kết quả sai lệch khiến nông dân phun sai thuốc bảo vệ thực vật, gây ngộ độc cây và thiệt hại kinh tế.
2. **Decoupled Verification (Tách rời xác thực loài và chẩn đoán bệnh):**  
   Tuyệt đối **KHÔNG** sử dụng mô hình bệnh lý tập đóng (`Model tong` 38 lớp) để suy đoán loài cây. Việc xác định loài cây phải độc lập hoàn toàn với việc suy luận bệnh lý.
3. **Explicit Context Confirmation (Xác nhận ngữ cảnh tường minh):**  
   Khuyến khích tối đa việc người dùng xác nhận loài cây trồng mục tiêu. Trí tuệ nhân tạo chỉ đóng vai trò hỗ trợ thẩm định (verification), không thay thế hoàn toàn ngữ cảnh canh tác thực tế.
4. **Zero Extra Cost (Không phát sinh chi phí):**  
   Toàn bộ kiến trúc kiểm soát đầu vào được xây dựng dựa trên thị giác máy tính truyền thống (OpenCV / NumPy / Pillow) và các checkpoint có sẵn, không thuê ngoài API tính phí hay hạ tầng điện toán đám mây đắt tiền.

---

## 2. QUY TRÌNH KIỂM SOÁT ĐẦU VÀO 3 LỚP (3-TIER PRE-INFERENCE GATEWAY)

Kiến trúc kiểm soát mới được tổ chức thành 3 chốt chặn độc lập trước khi kích hoạt bất kỳ mạng neuron chẩn đoán bệnh nào:

```mermaid
flowchart TD
    RawImg["Ảnh đầu vào (Raw Upload)"] --> Gate1["CHỐT 1: Tissue & Quality Gate\n(OpenCV / Heuristic)"]
    
    Gate1 -->|"Không có mô lá ($ExG \le 0$)"| State1["TRẠNG THÁI 1: NOT_A_LEAF\n(Dừng pipeline, 0 quota)"]
    Gate1 -->|"Mờ, thiếu sáng, cháy sáng"| State2["TRẠNG THÁI 2: IMAGE_QUALITY_LOW\n(Yêu cầu chụp lại, 0 quota)"]
    
    Gate1 -->|"ĐẠT CHẤT LƯỢNG MÔ LÁ"| Gate2["CHỐT 2: Crop Scope Gate\n(Xác nhận loài & Ngữ cảnh)"]
    
    Gate2 -->|"Cây ngoài danh mục (Táo, Nho, Hoa hồng...)"| State4["TRẠNG THÁI 4: UNSUPPORTED_CROP\n(Báo chưa hỗ trợ, 0 quota)"]
    Gate2 -->|"Chưa chọn cây & AI không chắc chắn"| State3["TRẠNG THÁI 3: CROP_UNCONFIRMED\n(Yêu cầu chọn cây, 0 quota)"]
    Gate2 -->|"Phát hiện bất thường / OOD"| State5["TRẠNG THÁI 5: OOD_SUSPECTED\n(Cảnh báo bất thường, 0 quota)"]
    
    Gate2 -->|"XÁC NHẬN ĐÚNG CÂY HỖ TRỢ"| Gate3["CHỐT 3: Disease Inference & Verification\n(Mô hình chuyên biệt ConvNeXt / ViT)"]
    
    Gate3 -->|"Confidence < 0.40 hoặc Margin < 0.10"| State6["TRẠNG THÁI 6: DIAGNOSIS_UNCERTAIN\n(Khuyên chụp thêm góc khác)"]
    Gate3 -->|"ĐẠT TOÀN BỘ TIÊU CHUẨN AN TOÀN"| State7["TRẠNG THÁI 7: DIAGNOSIS_AVAILABLE\n(Trả kết quả + Grad-CAM + Đơn giải pháp)"]

    style RawImg fill:#f8fafc,stroke:#64748b,stroke-width:2px
    style Gate1 fill:#e0f2fe,stroke:#0284c7,stroke-width:2px
    style Gate2 fill:#fef3c7,stroke:#d97706,stroke-width:2px
    style Gate3 fill:#dcfce7,stroke:#16a34a,stroke-width:2px
    style State1 fill:#fee2e2,stroke:#ef4444,stroke-width:1.5px
    style State2 fill:#fee2e2,stroke:#ef4444,stroke-width:1.5px
    style State3 fill:#fef08a,stroke:#ca8a04,stroke-width:1.5px
    style State4 fill:#fee2e2,stroke:#ef4444,stroke-width:1.5px
    style State5 fill:#fecaca,stroke:#dc2626,stroke-width:1.5px
    style State6 fill:#fed7aa,stroke:#ea580c,stroke-width:1.5px
    style State7 fill:#bbf7d0,stroke:#15803d,stroke-width:2px
```

---

## 3. VÒNG ĐỜI 7 TRẠNG THÁI CHẨN ĐOÁN (7-STATE DIAGNOSTIC LIFECYCLE)

Để đảm bảo tính minh bạch, nhất quán và an toàn tuyệt đối cho người nông dân cũng như các đối tác tích hợp qua API, hệ thống chuẩn hóa kết quả đầu ra theo **7 trạng thái duy nhất**:

| STT | Trạng thái (`status`) | Mã HTTP | Tiêu chí kích hoạt | Hành động của hệ thống | Trừ Quota? |
| :---: | :--- | :---: | :--- | :--- | :---: |
| **1** | `NOT_A_LEAF` | `422` | $ExG \le 0$, tỷ lệ màu lục/vàng/nâu < 12%, hoặc đặc trưng hình thái không khớp mô thực vật. | Từ chối ngay lập tức, hiển thị thông báo hướng dẫn người dùng chỉ chụp lá cây. | **KHÔNG** (0) |
| **2** | `IMAGE_QUALITY_LOW` | `422` | Độ biến thiên Laplacian < 60 (quá mờ), độ sáng trung bình < 35 (quá tối) hoặc > 230 (cháy sáng). | Yêu cầu chụp lại nơi đủ sáng, lấy nét rõ vào vết bệnh, tránh bóng râm gắt. | **KHÔNG** (0) |
| **3** | `CROP_UNCONFIRMED` | `422` / `200` | Người dùng để trống loài cây và điểm tin cậy nhận diện loài sơ bộ < 0.65. | Trả về danh sách gợi ý kèm nút bấm yêu cầu người dùng xác nhận loại cây trồng. | **KHÔNG** (0) |
| **4** | `UNSUPPORTED_CROP` | `200` | Xác nhận là cây trồng ngoài phạm vi (như Táo, Nho, Đào, Hoa hồng, Sầu riêng chưa có model bệnh). | Thông báo Gari hiện tập trung chẩn đoán 7 cây chủ lực, chưa hỗ trợ bệnh lý cây này. | **KHÔNG** (0) |
| **5** | `OOD_SUSPECTED` | `422` | Ảnh là lá cây nhưng vector đặc trưng bị phân tán mạnh, bất đồng pha giữa các nhánh mô hình. | Cảnh báo mẫu vật có dấu hiệu bất thường ngoài phân bố dữ liệu đã học, khuyên liên hệ chuyên gia. | **KHÔNG** (0) |
| **6** | `DIAGNOSIS_UNCERTAIN` | `200` | Thuộc 7 cây ưu tiên nhưng Top-1 confidence < 40% hoặc Top-1 - Top-2 < 10% (biểu hiện chồng lấn). | Trả về các khả năng nghi vấn kèm khuyến nghị chụp thêm mặt dưới lá hoặc kiểm tra rễ/thân. | **CÓ** (Tính 1 lượt) |
| **7** | `DIAGNOSIS_AVAILABLE` | `200` | Đạt đầy đủ tiêu chuẩn về mô lá, loài cây, và độ tự tin bệnh lý vững chắc ($\ge 40\%$). | Trả về kết quả chẩn đoán chính xác, bản đồ nhiệt Grad-CAM, biểu hiện bệnh và phác đồ điều trị. | **CÓ** (Tính 1 lượt) |

---

## 4. CƠ CHẾ GIẢI BẪY XÁC THỰC VÒNG TRÒN (BREAKING THE CIRCULAR TRAP)

Để khắc phục triệt để lỗi logic đã phân tích trong `GARI_CROP_ROUTING_AUDIT.md`, kiến trúc mới thiết lập **3 quy tắc ràng buộc sắt đá**:

### Quy tắc 1: Cấm tuyệt đối dùng `Model tong` làm Crop Classifier
* `Model tong` là mạng nơ-ron phân loại bệnh lý thuộc 38 lớp đóng. Vector đầu ra chỉ phản ánh xác suất có điều kiện $P(\text{Disease} \mid \text{PlantVillage})$.
* **Giải pháp:** Tách hoàn toàn khâu **Crop Identification** ra khỏi `Model tong`.
  * Nếu người dùng chọn cây thủ công: Sử dụng trực tiếp metadata loài để nạp mô hình chuyên biệt.
  * Nếu người dùng chọn chế độ tự động: Bắt buộc sử dụng bộ phân loại loài thực vật mở rộng (Open-World Plant Species Classifier) hoặc mô hình trích xuất đặc trưng không phụ thuộc 38 nhãn PlantVillage.

### Quy tắc 2: UI First — Bắt buộc xác nhận loài cây (Mandatory UX Confirmation)
* Trong nông nghiệp thực tế, người nông dân luôn biết rõ vườn nhà mình đang trồng Cà phê, Hồ tiêu hay Cà chua. Việc bắt AI phải "đoán mò" xem đó là cây gì trước khi bắt bệnh là một yêu cầu thừa thãi và tiềm ẩn rủi ro rất cao.
* **Thay đổi trên giao diện:**
  * Bổ sung trường chọn cây bắt buộc (Dropdown hoặc 7 icon trực quan) trên màn hình chụp ảnh.
  * Khi người dùng chụp từ camera, hệ thống mặc định chọn cây trồng của lô đất/nông trại gần nhất (từ GPS hoặc profile người dùng).
  * API Endpoint sẽ trả về cảnh báo `HTTP 400 (Bad Request)` hoặc trạng thái `CROP_UNCONFIRMED` nếu thiếu trường `crop`, trừ khi client gửi cờ xác nhận `allow_auto_crop=true`.

### Quy tắc 3: Kiểm tra tính nhất quán chéo (Cross-Model Consistency Check)
* Khi nạp mô hình chuyên biệt (ví dụ `models/Coffee`):
  * Mạng ConvNeXt của Cà phê được huấn luyện trên 4 lớp: Bệnh rỉ sắt (*Rust*), Đốm mắt cua (*Cercospora*), Đốm vi khuẩn (*Bacterial spot*), Khỏe mạnh (*Healthy*).
  * Nếu đưa một lá Cà chua vào mạng Cà phê, mạng Cà phê cũng có nguy cơ ép vào 1 trong 4 lớp trên.
  * **Cơ chế phòng vệ:** Áp dụng ngưỡng entropy cực đại (Maximum Entropy Filter) và kiểm tra khoảng cách đặc trưng (Cosine Distance to Feature Centroids). Nếu vector embedding của ảnh quá xa tâm cụm dữ liệu huấn luyện cà phê chuẩn, hệ thống tự động gắn nhãn `OOD_SUSPECTED`.

---

## 5. THIẾT KẾ ĐẶC TẢ CHI TIẾT CÁC CHỐT KIỂM SOÁT (DETAILED SPECIFICATIONS)

### 5.1. Chốt 1: Tissue & Quality Gate (Leaf Gate v2)
* **Công nghệ:** OpenCV / NumPy (Thời gian thực thi < 15ms trên CPU, 0 MB VRAM).
* **Tiêu chí định lượng:**
  1. $ExG = 2G - R - B$. Tỷ lệ pixel có $ExG > 15$ phải đạt tối thiểu $12\%$ tổng diện tích ảnh.
  2. Màu sắc thực vật: Tỷ lệ pixel thuộc dải HSV của lá cây (Green: $H \in [25, 85]$, Brown/Yellow: $H \in [10, 25]$ với $S > 40$) phải $\ge 15\%$.
  3. Độ sắc nét: Phương sai toán tử Laplacian $\sigma^2(\nabla^2 I) \ge 60.0$.
  4. Phơi sáng: Giá trị trung bình kênh V (HSV) nằm trong đoạn $[35, 230]$.
* **Xử lý ngoại lệ:** Nếu vi phạm bất kỳ tiêu chí nào, ngắt tiến trình ngay, trả về `NOT_A_LEAF` hoặc `IMAGE_QUALITY_LOW`.

### 5.2. Chốt 2: Crop Scope Gate (Xác nhận loài)
* **Đầu vào:** `crop_id` từ người dùng + Dữ liệu ảnh.
* **Xử lý:**
  * **Trường hợp A: Người dùng chọn cây trong 7 cây ưu tiên:**
    * Cà phê $\rightarrow$ Kiểm tra `models/Coffee` khả dụng $\rightarrow$ Chuyển Chốt 3.
    * Hồ tiêu $\rightarrow$ Kiểm tra `models/Black_Pepper` khả dụng $\rightarrow$ Chuyển Chốt 3.
    * Lúa $\rightarrow$ Kiểm tra `models/Rice` khả dụng $\rightarrow$ Chuyển Chốt 3.
    * Sầu riêng $\rightarrow$ Trả về ngay `UNSUPPORTED_CROP` kèm thông điệp: *"Gari đang xây dựng mô hình bệnh sầu riêng, hiện chỉ hỗ trợ theo dõi nhật ký và lịch sinh trưởng."*
    * Cà chua $\rightarrow$ Chuyển Chốt 3 (`models/Tomato` hoặc `Model tong`).
    * Ớt chuông $\rightarrow$ Chuyển Chốt 3 (`Model tong` 2 lớp Ớt chuông).
    * Ngô $\rightarrow$ Chuyển Chốt 3 (`models/Maize`).
  * **Trường hợp B: Người dùng KHÔNG chọn cây:**
    * Trả về ngay trạng thái `CROP_UNCONFIRMED`, dừng suy luận bệnh lý để tránh ngộ nhận OOD.

### 5.3. Chốt 3: Disease Inference & Verification
* **Đầu vào:** Ảnh chuẩn hóa theo chuẩn từng kiến trúc (ConvNeXt: ImageNet Mean/Std, ViT: $[0.5, 0.5, 0.5]$).
* **Ngưỡng an toàn bệnh lý:**
  * $P(\text{Top-1}) \ge 0.40$ (Độ tin cậy tối thiểu).
  * $P(\text{Top-1}) - P(\text{Top-2}) \ge 0.10$ (Khoảng cách an toàn biên).
  * Nếu $P(\text{Top-1}) < 0.40$: Trả về `DIAGNOSIS_UNCERTAIN`, kích hoạt cơ chế hiển thị danh sách nghi vấn và khuyến nghị thực địa.
  * Nếu thỏa mãn: Trả về `DIAGNOSIS_AVAILABLE`, xuất ảnh nhiệt Grad-CAM định vị tổn thương mô lá.
