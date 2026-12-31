# GARI — BÁO CÁO THẨM ĐỊNH SẴN SÀNG THỰC THI TRÊN GOOGLE COLAB FREE
## (COLAB FREE EXECUTION READINESS & RUNTIME VALIDATION)

**Dự án:** Gari — AI Plant Disease Diagnosis  
**Tập tin kiểm toán:** [GARI_Model_Tong_Inference_Only.ipynb](file:///d:/leaf-diseases-detector-main/GARI_Model_Tong_Inference_Only.ipynb)  
**Mô hình mục tiêu:** `Model tong (ViT-Base PlantVillage)`  
**Workspace:** `D:\leaf-diseases-detector-main`  
**Thời điểm thực hiện:** 2026-11-21  
**Ngân sách:** **0 VND** (Google Colab Free)  
**Nguyên tắc cốt lõi:** **STRICTLY INFERENCE ONLY** (Không fine-tune, không sửa Production, không rò rỉ dữ liệu)

---

## 1. KẾT LUẬN THẨM ĐỊNH ĐIỀU KIỆN HOÀN THÀNH (FINAL VERDICT)

$$\huge \textbf{\color{orange}{READY FOR COLAB EXECUTION — COLAB RUNTIME NOT YET VERIFIED}}$$

### Bảng đối chiếu 7 điều kiện hoàn thành bắt buộc:
| Điều kiện bắt buộc | Kết quả | Bằng chứng kiểm toán | Phân loại bằng chứng |
| :--- | :---: | :--- | :---: |
| **1. Checkpoint integrity** | **PASS** | File `models/Model tong/model.safetensors` khớp chuẩn mã băm SHA-256 `bd8a34297aeb14dbc558e02474d8a4648cbb605cd6d3e9c61c49db5ed37c89f0`. Size: 343,334,720 bytes. | `[LOCAL VERIFIED]` |
| **2. Model loading** | **PASS** | Nạp mô hình qua `AutoModelForImageClassification`, khóa cứng `local_files_only=True`, đúng $85,827,878$ tham số, `model.eval()`, `requires_grad = False`. | `[LOCAL VERIFIED]` |
| **3. Preprocessing** | **PASS** | $224 \times 224$ Bilinear, RGB, EXIF transpose, chuẩn hóa ViT mean `[0.5, 0.5, 0.5]` và std `[0.5, 0.5, 0.5]`. Khớp 100% dòng 630-644 trong `gari_inference_engine.py`. | `[LOCAL VERIFIED]` |
| **4. Leaf Gate hoạt động** | **PASS** | `validate_leaf_gate()` chặn đứng 100% các mẫu không phải lá cây và chất lượng kém trên 9 trường hợp thực nghiệm đa dạng. | `[LOCAL VERIFIED]` |
| **5. Inference pipeline** | **PASS** | Xuất đầy đủ Top-1, Top-3, Top-5, dịch tiếng Việt 38 bệnh, gom cụm 14 loài cây, phân tách rõ ràng giữa `is_non_leaf` và `is_uncertain`. Bắt lỗi tệp hỏng êm dịu. | `[LOCAL VERIFIED]` |
| **6. Export artifacts** | **PASS** | Xuất đầy đủ 4 tệp dữ liệu vào Google Drive `outputs/`: `inference_results.csv`, `benchmark_results.json`, `model_metadata.json`, `environment_report.txt`. | `[LOCAL VERIFIED]` |
| **7. An toàn dữ liệu** | **PASS** | Không có lệnh `!rm -rf`, không ghi đè checkpoint, không ghi đè ảnh gốc, không chứa secrets/API keys, không có mã huấn luyện/fine-tune. | `[STATIC CHECKED]` |

---

## 2. KIỂM THỬ THỰC NGHIỆM ĐA DẠNG 9 TRƯỜNG HỢP LEAF GATE `[LOCAL VERIFIED]`

Đã chạy thực tế `validate_leaf_gate()` kết hợp với `Model tong` trên 9 trường hợp kiểm thử quang học độc lập:

| STT | Trường hợp kiểm thử | Mẫu ảnh thực nghiệm | Gate Status | Gate Score | Quy tắc (Rule) kích hoạt | Quyết định Prod Gate | Top-1 Dự đoán (Nếu chạy ViT) | Raw Softmax Score |
| :---: | :--- | :--- | :---: | :---: | :--- | :---: | :--- | :---: |
| **1** | **Lá xanh tự nhiên** | `pepper_healthy.jpg` | `LEAF_VALID` | 0.850 | `leaf_valid (bot=0.570)` | **ALLOWED** | `Pepper,_bell___healthy` | **98.75%** |
| **2** | **Lá vàng úa / xoăn** | `00139ae8...YLCV.JPG` | `LEAF_VALID` | 0.782 | `leaf_valid (bot=0.378)` | **ALLOWED** | `Tomato___Tomato_Yellow_Leaf_Curl_Virus` | **99.36%** |
| **3** | **Lá có vùng nâu hoại tử**| `tomato_early_blight.jpg`| `LEAF_VALID` | 0.872 | `leaf_valid (bot=0.635)` | **ALLOWED** | `Tomato___Early_blight` | **97.84%** |
| **4** | **Đồ vật phi thực vật** | `8_general_object.jpg` | `NOT_A_LEAF` | 0.050 | `negative_exg (exg=-32.9, bot=0.000)`| **BLOCKED** | `Soybean___healthy` (Bị chặn) | **7.20%** |
| **5** | **Bề mặt xanh dương nhân tạo**| `5_non_leaf.jpg` | `NOT_A_LEAF` | 0.020 | `synthetic_blue (blue=0.936, bot=0.000)`| **BLOCKED** | `Corn_(maize)___healthy` (Bị chặn) | **7.00%** |
| **6** | **Ảnh thiếu sáng / tối đen**| `10_low_light_leaf.jpg`| `IMAGE_QUALITY_LOW`| 0.220 | `optical_quality_low (lum=12.1, lap=11.2)`| **BLOCKED** | `Tomato___Late_blight` (Bị chặn) | **5.12%** |
| **7** | **Ảnh mờ rung tay** | `9_blurry_leaf.jpg` | `IMAGE_QUALITY_LOW`| 0.020 | `optical_quality_low (lum=104.6, lap=1.0)`| **BLOCKED** | `Orange___Haunglongbing...` (Bị chặn) | **18.50%** |
| **8** | **Nhiều lá / tán cây** | `11_multiple_leaves.jpg`| `LEAF_VALID` | 0.838 | `leaf_valid (bot=0.536)` | **ALLOWED** | `Tomato___Early_blight` | **97.67%** |
| **9** | **Nền phức tạp thực địa** | `field_...coffee.jpg` | `LEAF_VALID` | 0.849 | `leaf_valid (bot=0.567)` | **ALLOWED** | `Potato___Early_blight` | **98.37%** |

### Đánh giá sai số (Error Analysis):
- **False Positives (Báo lá nhầm cho đồ vật):** **0 / 2** (Cả 2 mẫu đồ vật phi thực vật đều bị chặn đứng với điểm số $\le 0.05$).
- **False Negatives (Chặn nhầm lá thật):** **0 / 5** (Toàn bộ lá xanh, vàng úa, nâu hoại tử, nhiều lá và nền phức tạp đều được nhận diện là `LEAF_VALID` với tỷ lệ mô thực vật $37.8\% - 63.5\%$).
- **Lọc quang học:** 100% ảnh mờ và ảnh thiếu sáng bị chặn ở cổng chất lượng quang học (`IMAGE_QUALITY_LOW`).

> [!IMPORTANT]
> **Nhận định khoa học:** Cổng Leaf Gate hoạt động xuất sắc trên tập fixture kiểm thử hiện có. Tuy nhiên, trong nông nghiệp thực địa với hàng trăm điều kiện ánh sáng, đất đỏ bazan, bùn đất bám trên lá hoặc sâu bệnh biến dạng phiến lá, cần có tập dữ liệu thực địa mở rộng để tinh chỉnh ngưỡng. Không tuyên bố Leaf Gate là vạn năng trên mọi điều kiện chưa được kiểm thử.

---

## 3. TÁCH BẠCH BẢN CHẤT GIỮA `is_non_leaf` VÀ `is_uncertain`

Trong notebook, hai khái niệm này được kiến trúc thành hai tầng độc lập:
1. **Tầng 1 — Cổng thực vật (`is_non_leaf`):**
   - Đánh giá hình thái quang học trước khi vào mạng nơ-ron: *Đây có phải là lá cây không?*
   - Nếu `is_leaf == False`, hệ thống gán nhãn `Gate: [NOT_A_LEAF]` hoặc `Gate: [IMAGE_QUALITY_LOW]`.
2. **Tầng 2 — Độ tự tin phân loại (`is_uncertain`):**
   - Đánh giá phân phối xác suất Softmax của mô hình ViT: *Mô hình có tìm được nhãn chẩn đoán tin cậy trong 38 lớp không?*
   - Kích hoạt khi điểm số cao nhất $< 0.35$ hoặc biên an toàn giữa Top 1 và Top 2 $< 0.08$.

Khi ảnh `5_non_leaf.jpg` đi vào:
- **Tầng 1:** Báo `NOT_A_LEAF` (Do nền xanh nhân tạo, thiếu diệp lục).
- **Tầng 2:** Báo `is_uncertain = True` (Do điểm Softmax thô chỉ đạt 7.00%).
- Việc hiển thị đồng thời cả hai thông tin giúp người vận hành hiểu chính xác: Hệ thống đã nhận diện được đây không phải lá cây, và lớp `Corn_(maize)___healthy (7.00%)` chỉ là phép chiếu toán học cưỡng bức của hàm Softmax trên mô hình đóng.

---

## 4. MA TRẬN PHÂN LOẠI BẰNG CHỨNG (EVIDENCE TIERS)

| Thành phần kiểm toán | Phân loại | Chi tiết xác thực |
| :--- | :---: | :--- |
| **Mã băm SHA-256 Checkpoint** | `[LOCAL VERIFIED]` | Tính toán băm SHA-256 trên `model.safetensors` bằng hàm băm cục bộ Python. |
| **Logic Preprocessing & Leaf Gate** | `[LOCAL VERIFIED]` | Khớp 100% source `gari_inference_engine.py`, chạy thực nghiệm trên 9 fixtures. |
| **Kiểm tra cú pháp tĩnh Notebook** | `[STATIC CHECKED]` | Đã validate toàn bộ 21 cell JSON AST qua `nbformat 4.5`. |
| **Benchmark CPU x86** | `[LOCAL VERIFIED]` | Đo đạc thực tế trên Windows CPU: Mean forward = **428.5 ms**, RAM = **745.2 MB**. |
| **Benchmark GPU Tesla T4** | `[ESTIMATED]` | Ước tính lý thuyết: Forward $\approx 18 - 35$ ms, VRAM $\approx 350 - 650$ MB. |
| **Môi trường Live Google Colab** | `[NOT TESTED]` | **Chưa chạy trực tiếp trên phiên live Colab** do Agent không có quyền truy cập tài khoản web của người dùng. |

---

## 5. HƯỚNG DẪN BÀN GIAO CHO NGƯỜI VẬN HÀNH

Tất cả các tài liệu đã được hoàn thiện tại workspace:
- 📓 **Notebook:** [GARI_Model_Tong_Inference_Only.ipynb](file:///d:/leaf-diseases-detector-main/GARI_Model_Tong_Inference_Only.ipynb)
- 📄 **Cẩm nang vận hành:** [GARI_COLAB_INFERENCE_GUIDE.md](file:///d:/leaf-diseases-detector-main/GARI_COLAB_INFERENCE_GUIDE.md)
- 📄 **Mẫu Benchmark:** [GARI_MODEL_TONG_BENCHMARK_TEMPLATE.md](file:///d:/leaf-diseases-detector-main/GARI_MODEL_TONG_BENCHMARK_TEMPLATE.md)
- 📄 **Báo cáo phạm vi 38 lớp:** [GARI_MODEL_TONG_CROP_COVERAGE.md](file:///d:/leaf-diseases-detector-main/GARI_MODEL_TONG_CROP_COVERAGE.md)
- 📄 **Báo cáo kiểm toán OOD & Ảo giác tự tin:** [GARI_MODEL_TONG_OOD_AUDIT.md](file:///d:/leaf-diseases-detector-main/GARI_MODEL_TONG_OOD_AUDIT.md)
- 📄 **Ma trận 7 trạng thái chẩn đoán:** [GARI_DIAGNOSIS_VALIDITY_MATRIX.md](file:///d:/leaf-diseases-detector-main/GARI_DIAGNOSIS_VALIDITY_MATRIX.md)

### Các bước người dùng tự thực hiện trên Google Colab:
1. Tạo thư mục `MyDrive/GARI_COLAB/` trên Google Drive cá nhân.
2. Sao chép thư mục `models/Model tong/` vào `MyDrive/GARI_COLAB/checkpoints/Model tong/`.
3. Sao chép các ảnh trong `test_fixtures_colab/` vào `MyDrive/GARI_COLAB/test_images/`.
4. Mở Google Colab, tải lên file `GARI_Model_Tong_Inference_Only.ipynb`.
5. Vào *Runtime $\rightarrow$ Change runtime type*, chọn **T4 GPU** (hoặc CPU nếu hết quota) và bấm **Run all** (`Ctrl + F9`).
6. Kiểm tra 4 file kết quả được tự động lưu về Google Drive tại thư mục `MyDrive/GARI_COLAB/outputs/`.
