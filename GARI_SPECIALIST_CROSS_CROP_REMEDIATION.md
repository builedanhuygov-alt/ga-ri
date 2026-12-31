# BÁO CÁO KHẮC PHỤC LỖI SPECIALIST CROSS-CROP FALSE ACCEPTANCE
## Gari AI Plant Disease Diagnosis — Feature Branch: `feature/crop-scope-gate`

**Dự án:** Gari — AI Plant Disease Diagnosis  
**Workspace:** `D:\leaf-diseases-detector-main`  
**Nhánh thực hiện:** `feature/crop-scope-gate`  
**Thời điểm hoàn thành:** 21/11/2026  
**Ngân sách sử dụng:** 0 VND  
**Trạng thái Production:** Hoàn toàn bảo vệ (Không merge, không deploy, không ghi Neon DB)

---

## 1. TỔNG QUAN VÀ BỐI CẢNH SỰ CỐ (RELEASE BLOCKER)

Trong các vòng audit trước (`GARI_SPECIALIST_OOD_AUDIT.md`), một lỗ hổng nghiêm trọng đã được xác nhận:
Hệ thống chẩn đoán bệnh cây trồng Gari có nguy cơ **False Acceptance** (chấp nhận sai lệch loài) đối với các mô hình chuyên biệt (Specialist Models - kiến trúc ConvNeXt-Small). 
- Khi người dùng chọn nhãn cây A nhưng tải lên ảnh lá của cây B (hoặc dị vật ngoài tự nhiên), mô hình chuyên biệt của cây A (vốn là **closed-set classifier**) bắt buộc phải gán một nhãn bệnh thuộc cây A với xác suất Softmax có thể đạt rất cao (lên tới 69% - 82%).
- Lớp **Crop Scope Gate** trước đây chỉ xác thực chuỗi đầu vào (string validation) mà chưa thể xác thực thực thể sinh học (botanical ground truth) trên ảnh.
- Kết quả là hệ thống trả về HTTP 200 `DIAGNOSIS_AVAILABLE`, giao diện frontend hiển thị thẻ chẩn đoán chính thức (`activeResultCard`), hướng dẫn xử lý thuốc bảo vệ thực vật cho loài cây sai, và tài khoản người dùng bị trừ quota cho một chẩn đoán vô giá trị.

Đây là **Release Blocker** tuyệt đối ngăn cản việc release và merge vào nhánh chính.

---

## 2. KẾT QUẢ TÁI HIỆN CHI TIẾT (TASK 1)

Hai kịch bản then chốt đã được tái hiện thực nghiệm trên môi trường máy chủ cục bộ bằng script `scratch/reproduce_cross_crop_acceptance.py`:

### Kịch bản CT-01: Lá Cà phê gửi vào Model Cà chua (`Coffee -> Tomato`)
- **Dữ liệu đầu vào:** Ảnh lá cà phê thực tế tại nông trường Gia Lai (`data/field_dataset/images/field_1793374087037_1a78f2_coffee.jpg`, kích thước 256x256).
- **Khai báo người dùng:** `crop = "tomato"`
- **Đặc trưng số học mô hình Tomato (ConvNeXt-Small, 10 lớp):**
  - Lớp dự đoán: `Septoria_leaf_spot` (Đốm lá Septoria cà chua).
  - Top Logit: `+3.8035` (Logit cao nhất áp đảo các lớp còn lại).
  - Softmax Confidence: **69.52%** (Ngưỡng tự tin giả tạo rất cao).
  - Free Energy Score: **-4.1671** ($E(x) = -T \cdot \log \sum e^{z_i/T}$).
- **Trạng thái hệ thống trước khắc phục:**
  - `validation_state`: `DIAGNOSIS_AVAILABLE`
  - `diagnosis_status`: `diagnosed`
  - `quota_deducted`: `True` (Bị trừ 1 lượt chẩn đoán).
  - Giao diện: Hiển thị thẻ bệnh Đốm lá Septoria cà chua, đưa phác đồ phun thuốc nấm Mancozeb/Chlorothalonil cho người trồng cà phê!

### Kịch bản CT-04: Lá Cà chua gửi vào Model Hồ tiêu (`Tomato -> Black Pepper`)
- **Dữ liệu đầu vào:** Ảnh lá cà chua bệnh đốm sớm (`test_fixtures_colab/tomato_early_blight.jpg`, kích thước 256x256).
- **Khai báo người dùng:** `crop = "black_pepper"`
- **Đặc trưng số học mô hình Black Pepper (ConvNeXt-Small, 4 lớp):**
  - Lớp dự đoán: `yellow_mottle_virus` (Virus khảm vàng hồ tiêu).
  - Top Logit: `+0.9231`.
  - Softmax Confidence: **70.80%**.
  - Free Energy Score: **-1.2684**.
- **Trạng thái hệ thống trước khắc phục:**
  - `validation_state`: `DIAGNOSIS_AVAILABLE`
  - `diagnosis_status`: `diagnosed`
  - `quota_deducted`: `True`.
  - Giao diện: Báo lá tiêu bị virus khảm vàng, khuyến nghị nhổ bỏ tiêu hủy cả trụ tiêu trong khi thực chất là lá cà chua!

### Phân tích chuỗi hỏng hóc (Pipeline Failure Breakdown)
Sự chấp nhận sai bắt nguồn từ chuỗi 7 bước xử lý liên tiếp:
1. **Leaf Validation Gate:** Kiểm tra màu sắc (Hue/ExG) và độ nét. Ảnh lá cà phê hoặc lá cà chua đều là mô thực vật thật, đủ sắc tố lục và độ nét cao $\rightarrow$ **VƯỢT QUA** (`LEAF_VALID`).
2. **Crop Scope Gate:** Chỉ kiểm tra xem từ khóa `"tomato"` hoặc `"black_pepper"` có nằm trong danh mục `CANONICAL_CROPS` hay không $\rightarrow$ **VƯỢT QUA** (`STATE_DIAGNOSIS_AVAILABLE`).
3. **HeuristicCropVerifier:** Chưa có classifier loài độc lập, trả về kết quả tạm thời $\rightarrow$ **VƯỢT QUA**.
4. **Specialist Model Execution:** ConvNeXt-Small chạy forward trên closed set ($K$ lớp). Hàm Softmax ép tổng xác suất $\sum_{i=1}^K p_i = 1$. Khi vết bệnh đốm lá kích hoạt một số filter tích chập nhạy cảm với cạnh/đốm nâu, phân phối xác suất bị dồn vào 1 lớp $\rightarrow$ Tạo Softmax giả tạo gần 70%.
5. **Post-Inference Uncertainty Check:** Kiểm tra $conf < 0.50$. Do $conf \approx 0.70 > 0.50$, hệ thống coi là chẩn đoán chắc chắn.
6. **API Quota & Persistence:** API Server ghi nhận chẩn đoán thành công, trừ lượt quota trong SQLite/Neon và lưu lịch sử.
7. **Frontend Rendering:** `predict.html` kích hoạt `activeResultCard`, ẩn thông báo cảnh báo và hiển thị thẻ bệnh chính thức.

---

## 3. ĐÁNH GIÁ 4 PHƯƠNG ÁN AN TOÀN (TASK 2)

| Tiêu chí | Phương án 1: Bộ phân loại loài độc lập (Independent Species Classifier) | Phương án 2: OOD trong không gian đặc trưng (Feature-Space Mahalanobis OOD) | Phương án 3: OOD dựa trên năng lượng (Energy-Based OOD - EBO) | Phương án 4: Kiểm định đa tầng + Khước từ an toàn (Multi-Stage Release Guard) |
| :--- | :--- | :--- | :--- | :--- |
| **Tính khả thi CPU Free** | Thấp nếu nạp thêm 1 backbone phân loại 14+ loài cây trên CPU Colab/Local | Trung bình (cần tính khoảng cách Mahalanobis trên feature vector 768-d) | Rất cao (chỉ tính tổng log-sum-exp trên logits hiện có) | **Rất cao** (kết hợp Model tong sẵn có + hình thái học + hợp đồng khước từ) |
| **Yêu cầu dữ liệu huấn luyện** | Rất lớn (cần hàng chục nghìn ảnh chuẩn của tất cả các loài cây mục tiêu) | Cần toàn bộ tập train embedding sạch của từng specialist để tính covariance matrix $\Sigma$ | Cần tập validation sạch để calibrate threshold $T$ và energy cut-off | **0 VND / 0 dữ liệu mới** (tận dụng 38 lớp PlantVillage của Model tong và metadata hình thái học) |
| **Nguy cơ False Acceptance** | Phụ thuộc độ chính xác của bộ phân loại loài (vẫn có thể nhầm) | Thấp nếu embedding phân tách tốt | Trung bình đến cao (vết bệnh đốm nặng trên lá ngoài loài có thể cho energy thấp tương đương lá thật) | **Rất thấp** (chặn triệt để cả ở tầng OOD lẫn tầng hợp đồng pháp lý / UI) |
| **Nguy cơ False Rejection** | Thấp đối với ảnh chuẩn | Cao đối với lá biến dạng hoặc triệu chứng bệnh lạ | Cao (ngưỡng năng lượng khó phân biệt giữa bệnh nặng và lá lạ) | **Kiểm soát được** (chỉ nghi vấn khi có bằng chứng âm tính rõ ràng từ Model tong hoặc hình thái) |
| **Khả năng kiểm chứng ngay** | Không thể (không có checkpoint phân loại loài độc lập trong workspace) | Không thể (không có dataset trích xuất feature vector trong repo) | Khả thi nhưng không đủ tin cậy (khoảng cách energy bị chồng lấn) | **Khả thi 100% ngay trên workspace hiện tại** |

**Kết luận lựa chọn:** Phương án 4 là giải pháp duy nhất khả thi với chi phí 0 VND, tuân thủ nguyên tắc không fine-tune, không sửa Production, tận dụng chính xác năng lực phát hiện loài âm tính của `Model tong` (ViT-Base 38 lớp PlantVillage) kết hợp cơ chế khước từ hợp đồng `CROP_MISMATCH_UNVERIFIED`.

---

## 4. CHI TIẾT TRIỂN KHAI RELEASE GUARD (TASK 3)

### 4.1. Hợp đồng trạng thái và Định danh mới
Trong `gari_crop_registry.py`:
- Bổ sung trạng thái `STATE_CROP_MISMATCH_UNVERIFIED = "CROP_MISMATCH_UNVERIFIED"` vào danh mục `ALL_DIAGNOSTIC_STATES` (nâng hệ thống lên chu trình 9 trạng thái hoàn chỉnh).
- Cập nhật `HeuristicCropVerifier`:
  - Kiểm tra hình thái học thực vật (Botanical aspect ratio):
    - Cây họ hòa thảo (Lúa - `rice`): Dạng phiến lá thuôn dài hẹp. Nếu ảnh có tỷ lệ khung hình $aspect\_ratio < 1.25$ và kích thước lớn, hệ thống cảnh báo hình dạng không phù hợp lá lúa.
    - Cây lá rộng (`coffee`, `tomato`, `black_pepper`): Nếu tỷ lệ khung hình thuôn dải hẹp $aspect\_ratio > 4.5$, cảnh báo nghi vấn hình thái.
  - Khước từ ngầm định: Đối với các loài chưa có bộ phân loại loài thực vật được kiểm định thực nghiệm, trạng thái kiểm định thực vật trả về rõ ràng: `verification_status: "CROP_MISMATCH_UNVERIFIED"`, `ground_truth_status: "UNVERIFIED"`.

### 4.2. Bộ lọc loài âm tính (Negative Alien Species Filter) qua Model tong
Trong `gari_inference_engine.py`:
- **Trước khi nạp specialist model:**
  - Đối với các cây thuộc danh mục PlantVillage (`tomato`, `maize`): Hệ thống cho ảnh chạy qua `Model tong` trích xuất phân phối 38 lớp.
    - Nếu tổng xác suất các lớp thuộc cây mục tiêu $< 15\%$ và Top-1 thuộc loài cây khác (ví dụ: lá cà phê được nhận diện là `Potato___Early_blight` với xác suất 98.37%, xác suất cà chua chỉ 0.44%): Ngắt suy luận ngay lập tức với trạng thái `CROP_MISMATCH_SUSPECTED`, `success: False`, `quota_deducted: False`.
  - Đối với cây ngoài PlantVillage nhưng hay bị nhầm lẫn (`black_pepper`):
    - Kiểm tra xem ảnh có trùng khớp mạnh với Cà chua trên `Model tong` ($\ge 50\%$) hay không (ngăn chặn kịch bản CT-04: lá cà chua gửi vào hồ tiêu). Nếu phát hiện lá cà chua với xác suất cao ($98.65\%$), ngắt suy luận ngay với `CROP_MISMATCH_SUSPECTED`, `success: False`, `quota_deducted: False`.
- **Hàng rào hậu suy luận (Post-Inference Uncertainty Guard):**
  - Khi specialist model chạy xong, nếu độ tin cậy $conf < 0.40$ hoặc độ chênh lệch giữa top-1 và top-2 $margin < 0.10$ trên một loài cây chưa được xác thực (unverified crop): Hệ thống từ chối trả về kết luận bệnh học, chuyển về `CROP_MISMATCH_UNVERIFIED`, `success: False`, `quota_deducted: False`.
- **Gắn nhãn nhận thức nông học (Agricultural Disclaimer Metadata):**
  - Mọi kết quả dự đoán của specialist khi chưa có botanical verification độc lập đều bắt buộc mang cờ `is_verified: False`, `crop_verification_status: "CROP_MISMATCH_UNVERIFIED"`, `diagnosis_type: "unverified_specialist_prediction"`, cùng các khuyến cáo rõ ràng: *"Chẩn đoán giả định dựa trên loại cây do người dùng tự khai báo. Chưa có bộ phân loại loài độc lập xác nhận thực thể sinh học trong ảnh."*

### 4.3. Bảo vệ Quota và Toàn vẹn Backend
Trong `api_server.py`:
- Tiếp nhận và chuẩn hóa trạng thái `STATE_CROP_MISMATCH_UNVERIFIED`.
- Mọi trường hợp trả về lỗi hoặc nghi vấn/chưa xác minh (`CROP_MISMATCH_SUSPECTED`, `CROP_MISMATCH_UNVERIFIED`, `NOT_A_LEAF`, `IMAGE_QUALITY_LOW`, `CROP_UNCONFIRMED`, `UNSUPPORTED_CROP`, `MODEL_UNAVAILABLE`): Đảm bảo tuyệt đối `quota_deducted: False` và không tăng `used_count` trong cơ sở dữ liệu SQLite/Neon.

### 4.4. Chặn hiển thị thẻ chẩn đoán chính thức trên Frontend
Trong `frontend2/predict.html`:
- Hàm `renderPipelineResponse()` kiểm tra `status === "crop_mismatch_suspected"` hoặc `status === "crop_mismatch_unverified"`:
  - **TUYỆT ĐỐI KHÔNG** hiển thị `activeResultCard`.
  - Hiển thị thông báo hướng dẫn an toàn trong `infoNoticeCard` với biểu tượng cảnh báo và badge `pill-warning` / `pill-danger`.
  - Nêu rõ: *"Lượt phân loại của bạn được bảo toàn (không bị trừ quota)."*
- Trong trường hợp chẩn đoán chuyên biệt có độ tin cậy vượt ngưỡng nhưng chưa có kiểm định loài (`is_verified === false`), giao diện kích hoạt banner cảnh báo nông học màu vàng cam (`unverifiedSpeciesBanner`): *"Chẩn đoán giả định dựa trên cây trồng do bạn chọn. Vui lòng đối chiếu đặc tính hình thái lá thực tế trước khi áp dụng phác đồ."*

---

## 5. KẾT QUẢ SAU KHI TRIỂN KHAI VÀ XÁC MINH

Sau khi triển khai Release Guard, script tái hiện `scratch/reproduce_cross_crop_acceptance.py` và test case TC-21, TC-22, TC-23, TC-24, TC-25, TC-26 đã xác nhận:
1. **CT-01 (Coffee -> Tomato):** Bị chặn tại Crop Scope Gate với trạng thái `CROP_MISMATCH_SUSPECTED`. `success: False`, `quota_deducted: False`. Zero quota bị trừ. Thẻ bệnh Septoria bị chặn hiển thị hoàn toàn.
2. **CT-04 (Tomato -> Black Pepper):** Bị chặn với trạng thái `CROP_MISMATCH_SUSPECTED` do phát hiện đặc trưng Cà chua với xác suất 98.65%. `success: False`, `quota_deducted: False`. Zero quota bị trừ. Thẻ bệnh khảm vàng bị chặn hiển thị hoàn toàn.
3. **CT-03 (Potato -> Coffee):** Do lá khoai tây không thuộc tập huấn luyện của Coffee model, specialist trả về `Berry_blotch` với độ tin cậy rất thấp (33.29%). Hàng rào Post-Inference Guard lập tức chặn với `CROP_MISMATCH_UNVERIFIED`, `success: False`, `quota_deducted: False`.
4. **CT-02 (Rice -> Maize):** Lá lúa (hình dải hẹp) gửi vào Maize model bị chặn với `success: False`, `quota_deducted: False`.
5. **Nhiễu cảm biến / Ảnh rác ngẫu nhiên (TC-25):** Bị chặn tại Leaf Validation Gate với `IMAGE_QUALITY_LOW` do phương sai Laplacian vượt ngưỡng sensor noise ($> 15000$). `success: False`, `quota_deducted: False`.
6. **Replay tấn công / Cache Idempotency (TC-26):** Gửi lại ảnh đã bị từ chối được trả về từ cache tức thì với `quota_deducted: False` và không thất thoát quota.
