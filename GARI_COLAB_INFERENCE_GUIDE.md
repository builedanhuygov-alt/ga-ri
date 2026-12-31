# GARI — CẨM NANG VẬN HÀNH THỰC THI TRÊN GOOGLE COLAB FREE
## (OPERATOR RUNTIME & EXECUTION GUIDE)

**Dự án:** Gari — AI Plant Disease Diagnosis  
**Tập tin Notebook:** [GARI_Model_Tong_Inference_Only.ipynb](file:///d:/leaf-diseases-detector-main/GARI_Model_Tong_Inference_Only.ipynb)  
**Mục tiêu:** Chạy suy luận và benchmark mô hình `Model tong` hoàn toàn miễn phí trên Google Colab Free.  
**Ngân sách:** **0 ĐỒNG** — Không phát sinh bất kỳ chi phí nào.  
**Chế độ:** STRICTLY INFERENCE ONLY — Không fine-tune, không sửa Production.

---

## 1. CÁC BƯỚC NGƯỜI VẬN HÀNH BẮT BUỘC TỰ THỰC HIỆN

> [!IMPORTANT]
> Vì Agent AI không có quyền truy cập vào tài khoản Google cá nhân của bạn, bạn cần tự thực hiện **3 bước chuẩn bị thủ công** dưới đây trên trình duyệt của mình:

### Bước 1 — Thiết lập thư mục trên Google Drive cá nhân
1. Mở [Google Drive](https://drive.google.com).
2. Tạo thư mục chính tại gốc Drive: `MyDrive/GARI_COLAB/`.
3. Tạo các thư mục con bên trong theo đúng cấu trúc chuẩn sau:
   ```
   MyDrive/GARI_COLAB/
   ├── checkpoints/
   │   └── Model tong/
   │       ├── config.json
   │       ├── model.safetensors
   │       ├── preprocessor_config.json
   │       └── README.md
   ├── test_images/
   │   ├── pepper_healthy.jpg
   │   ├── pepper_bacterial_spot.jpg
   │   ├── tomato_early_blight.jpg
   │   ├── potato_late_blight.jpg
   │   ├── test_leaf.jpg
   │   ├── 5_non_leaf.jpg
   │   └── 10_low_light_leaf.jpg
   └── outputs/
   ```

### Bước 2 — Sao chép tệp từ máy tính lên Google Drive
- **Checkpoint:** Vào thư mục `D:\leaf-diseases-detector-main\models\Model tong`, kéo thả toàn bộ thư mục `Model tong` vào thư mục `MyDrive/GARI_COLAB/checkpoints/` trên Google Drive.
  *(File `model.safetensors` nặng khoảng 327.43 MB, thời gian tải lên mất khoảng 1-2 phút).*
- **Ảnh kiểm thử:** Vào thư mục `D:\leaf-diseases-detector-main\test_fixtures_colab\`, kéo thả các file ảnh vào thư mục `MyDrive/GARI_COLAB/test_images/`.

### Bước 3 — Mở và tải Notebook lên Google Colab
1. Mở trình duyệt và truy cập [Google Colab](https://colab.research.google.com).
2. Chọn thẻ **Upload (Tải lên)** và chọn tệp `GARI_Model_Tong_Inference_Only.ipynb` từ thư mục `D:\leaf-diseases-detector-main\`.

---

## 2. HƯỚNG DẪN CHỌN PHẦN CỨNG (GPU / CPU) VÀ CHẠY "RUN ALL"

### A. Chọn Hardware Accelerator
1. Trên giao diện Colab, vào menu: **Runtime (Thời gian chạy)** $\rightarrow$ **Change runtime type (Thay đổi loại thời gian chạy)**.
2. Tại mục *Hardware accelerator*:
   - **Chọn T4 GPU (Khuyến nghị):** Để đạt tốc độ suy luận nhanh nhất ($\approx 18 - 35$ ms/ảnh).
   - **Chọn CPU (Chế độ Fallback miễn phí vô hạn):** Nếu Colab thông báo hết hạn mức GPU trong ngày. Notebook đã được lập trình để tự động nhận diện và chạy an toàn trên CPU ($\approx 428$ ms/ảnh) mà không cần sửa code.
3. Bấm **Save (Lưu)**.

### B. Chạy toàn bộ Notebook bằng một thao tác ("Run all")
- Nhấn tổ hợp phím **`Ctrl + F9`** (hoặc vào menu **Runtime** $\rightarrow$ **Run all**).
- Tại **Cell 2**, Colab sẽ hiển thị cửa sổ yêu cầu cấp quyền kết nối Google Drive $\rightarrow$ Chọn **Connect to Google Drive** và cấp quyền.
- Quá trình chạy sẽ tự động diễn ra từ Cell 1 đến Cell 10 mà **không yêu cầu bất kỳ thao tác gõ lệnh hay nhập liệu thủ công nào**.

---

## 3. CÁCH KIỂM TRA 4 TẬP TIN KẾT QUẢ ĐẦU RA (OUTPUTS)

Sau khi Cell 10 hoàn tất, toàn bộ kết quả đã được lưu vĩnh viễn trên Google Drive của bạn tại đường dẫn `MyDrive/GARI_COLAB/outputs/`. Bạn có thể mở trực tiếp để xem:

1. **`inference_results.csv`:** Bảng tổng hợp kết quả suy luận từng ảnh (Tên ảnh, Gate Status thực vật, Cây trồng dự đoán, Bệnh chẩn đoán, Điểm Softmax thô, Cờ bất định, Độ trễ ms).
2. **`benchmark_results.json`:** Báo cáo đo đạc hiệu năng chi tiết (Thời gian load checkpoint, Warm-up, Độ trễ Mean/P50/P95 của 10 lần chạy, Throughput FPS, CPU RAM, Peak GPU VRAM).
3. **`model_metadata.json`:** Thông số kỹ thuật mô hình (Mã băm SHA-256, Kiến trúc ViT, 85.8M tham số, Input 224x224, Chuẩn hóa mean/std 0.5).
4. **`environment_report.txt`:** Bản ghi tóm tắt môi trường máy chủ Google Colab đã thực thi.

---

## 4. XỬ LÝ SỰ CỐ THƯỜNG GẶP (TROUBLESHOOTING)

| Tình huống sự cố | Nguyên nhân | Biện pháp xử lý |
| :--- | :--- | :--- |
| **Lỗi: `SHA-256 không khớp!` tại Cell 5** | File `model.safetensors` tải lên Google Drive bị đứt mạng hoặc tải chưa xong. | Kiểm tra lại kích thước file trên Drive có đúng `343,334,720 bytes` không. Tải lại file từ máy tính lên Drive. |
| **Lỗi: `Không tìm thấy checkpoint` tại Cell 5** | Thư mục đặt sai vị trí trên Google Drive. | Đảm bảo đường dẫn chính xác là: `MyDrive/GARI_COLAB/checkpoints/Model tong/model.safetensors`. |
| **Colab báo hết hạn mức GPU (Quota Exceeded)** | Google Colab Free giới hạn thời lượng GPU mỗi ngày. | Vào menu *Runtime $\rightarrow$ Change runtime type*, chuyển sang **CPU**. Notebook sẽ tự động chạy chế độ `CPU MODE`. |
| **Colab tự động ngắt kết nối (Session Disconnected)** | Quá thời gian nhàn rỗi (idle timeout) của Colab Free. | Không lo mất dữ liệu vì checkpoint và ảnh đã lưu trên Drive. Chỉ cần kết nối lại runtime và bấm **Run all** lại. |
| **Ảnh báo lỗi `cannot identify image file`** | File upload bị lỗi định dạng hoặc hỏng header. | Notebook đã có cơ chế bắt lỗi an toàn, ghi nhận trạng thái `ERROR` vào file CSV mà không làm gián đoạn các ảnh khác. |
