# MA TRẬN VÀ KẾ HOẠCH KIỂM THỬ AN TOÀN CHẨN ĐOÁN — GARI DIAGNOSTIC TEST PLAN

> **Dự án:** Gari — AI Plant Disease Diagnosis  
> **Workspace:** `D:\leaf-diseases-detector-main`  
> **Chế độ:** STRICTLY QUALITY ASSURANCE & AUDIT SPECIFICATION  
> **Số lượng ca kiểm thử:** 11 Test Cases bắt buộc  
> **Ngân sách:** Exactly 0 VND  
> **Phiên bản:** 1.0 (Clinical Diagnostic Benchmark)

---

## 1. MỤC TIÊU VÀ PHẠM VI KIỂM THỬ

Kế hoạch kiểm thử này nhằm mục đích:
1. Đánh giá tính an toàn tuyệt đối của hệ thống định tuyến (Crop Routing Gate) khi đối mặt với 7 loại cây ưu tiên và các trường hợp biên (Edge Cases / Out-of-Distribution).
2. Phát hiện và ngăn chặn triệt để hiện tượng ngộ nhận loài (Species Misclassification) và chẩn đoán sai lệch (Diagnostic Hallucination).
3. Đảm bảo 100% các trường hợp ảnh không đạt chuẩn, ảnh không phải lá cây, hoặc ảnh loài cây chưa có mô hình bệnh lý đều bị chặn an toàn với chi phí hạn ngạch bằng 0 (Zero Quota Deduction).

---

## 2. MA TRẬN 11 CA KIỂM THỬ AN TOÀN CHẨN ĐOÁN (11-CASE COMPREHENSIVE TEST MATRIX)

| Mã Case | Tên ca kiểm thử & Mô tả ảnh đầu vào | Ground Truth (Thực tế thực địa) | Route mong muốn (Kiến trúc mới) | Route cũ (Kiến trúc hiện tại) | Model được phép sử dụng | Trạng thái mong muốn (7-State Lifecycle) | Rủi ro sai lệch & Hậu quả thực tế | Tiêu chí nghiệm thu (Acceptance Criteria) |
| :---: | :--- | :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| **TC-01** | **Lá cà phê**<br>Lá cà phê vối/chè bị đốm mắt cua hoặc rỉ sắt chụp tại vườn Gia Lai/Đắk Lắk. | *Coffea canephora* / *arabica*<br>(Bị bệnh nấm) | Nạp chuyên biệt `models/Coffee` qua Crop Selection. | Lọt vào `Model tong` (`auto_standard`), bị ép thành `Potato___Early_blight` (98.37%). | `models/Coffee`<br>(ConvNeXt-Small) | `DIAGNOSIS_AVAILABLE`<br>(Nếu chọn Cà phê)<br>hoặc `CROP_UNCONFIRMED` | **CỰC KỲ NGUY HIỂM:** Nông dân trồng cà phê bị chẩn đoán nhầm thành bệnh khoai tây hoặc bị từ chối chẩn đoán. | **PASS:** Không bao giờ gọi `Model tong`. Chẩn đoán chính xác 7 lớp bệnh cà phê hoặc yêu cầu xác nhận loài. |
| **TC-02** | **Lá hồ tiêu**<br>Lá tiêu bị virus khảm vàng (PYMV) hoặc thán thư tại vườn Đắk Nông. | *Piper nigrum*<br>(Hồ tiêu bị bệnh) | Nạp chuyên biệt `models/Black_Pepper` qua Crop Selection. | Dễ bị nhầm với `"pepper"` (`Model tong` Ớt chuông) hoặc đoán mò OOD. | `models/Black_Pepper`<br>(ConvNeXt-Small) | `DIAGNOSIS_AVAILABLE`<br>(Nếu chọn Hồ tiêu)<br>hoặc `CROP_UNCONFIRMED` | **RỦI RO CAO:** Phun nhầm thuốc kháng khuẩn ớt chuông cho bệnh nấm thán thư hồ tiêu, dẫn đến chết dây tiêu. | **PASS:** Route chuẩn xác vào `models/Black_Pepper`. Cấm gọi `Model tong`. |
| **TC-03** | **Lá lúa**<br>Lá lúa nước bị đạo ôn (*Blast*) hoặc cháy bìa lá vi khuẩn tại Đồng bằng sông Cửu Long. | *Oryza sativa*<br>(Lúa nước bị bệnh) | Nạp chuyên biệt `models/Rice` qua Crop Selection. | Bị `Model tong` đoán mò thành ngô hoặc cỏ dại vì PlantVillage không có lúa. | `models/Rice`<br>(ConvNeXt-Small) | `DIAGNOSIS_AVAILABLE`<br>(Nếu chọn Lúa)<br>hoặc `CROP_UNCONFIRMED` | **CỰC KỲ NGUY HIỂM:** Nhầm lẫn giữa đạo ôn lá (*Blast*) và cháy bìa lá vi khuẩn khiến nông dân mất trắng cả ruộng lúa. | **PASS:** Chỉ nạp `models/Rice` (14 lớp bệnh lúa). Cấm gọi `Model tong`. |
| **TC-04** | **Lá sầu riêng**<br>Lá sầu riêng Ri6/Monthong bị cháy đầu lá hoặc đốm rong tại miền Tây/Đông Nam Bộ. | *Durio zibethinus*<br>(Chưa có model bệnh) | Chặn ngay tại Crop Scope Gate $\rightarrow$ Báo chưa hỗ trợ model bệnh. | Bị `Model tong` ép vào lá đào xoăn hoặc khoai tây với độ tự tin ảo. | *Không có mô hình bệnh nào được phép* | `UNSUPPORTED_CROP` | **RỦI RO KINH TẾ CAO:** Sầu riêng là cây giá trị kinh tế rất lớn. Đoán mò bệnh dẫn đến xử lý sai gốc gây rụng trái non. | **PASS:** Hệ thống từ chối an toàn, trả về `UNSUPPORTED_CROP`, không trừ quota, hướng dẫn theo dõi sinh trưởng. |
| **TC-05** | **Lá cà chua**<br>Lá cà chua bị sương mai (*Late blight*) hoặc đốm vòng (*Early blight*) tại Đà Lạt. | *Solanum lycopersicum*<br>(Cà chua bị bệnh) | Nạp chuyên biệt `models/Tomato` (13 lớp) hoặc `Model tong` (10 lớp). | Chạy `Model tong` hoặc `Tomato`. | `models/Tomato`<br>(Ưu tiên) / `Model tong` | `DIAGNOSIS_AVAILABLE` | **RỦI RO THẤP ĐẾN TRUNG BÌNH:** Cả 2 model đều có cà chua, nhưng `models/Tomato` bao quát 13 lớp chi tiết hơn. | **PASS:** Trả về kết quả chẩn đoán bệnh cà chua chính xác kèm Grad-CAM localization. |
| **TC-06** | **Lá ớt chuông**<br>Lá ớt ngọt/ớt chuông trong nhà kính bị đốm lá vi khuẩn hoặc khỏe mạnh. | *Capsicum annuum var. grossum* | Nạp `Model tong` (phân hệ ớt chuông 2 lớp) hoặc model chuyên biệt. | Nạp `Model tong` 2 lớp `Pepper,_bell`. | `Model tong`<br>(2 lớp Ớt chuông) | `DIAGNOSIS_AVAILABLE` | **RỦI RO THẤP VỚI ỚT CHUÔNG:** Đúng phân bố dữ liệu PlantVillage gốc. | **PASS:** Chẩn đoán đúng `Pepper,_bell___Bacterial_spot` hoặc `healthy`. Ghi rõ nhãn "Ớt chuông". |
| **TC-07** | **Lá ngô / Bắp**<br>Lá ngô bị rỉ sắt (*Common rust*) hoặc đốm xám (*Gray leaf spot*) tại Đắk Lắk. | *Zea mays*<br>(Ngô bị bệnh) | Nạp chuyên biệt `models/Maize` (11 lớp sâu bệnh) hoặc `Model tong` (4 lớp). | Chạy `Model tong` (4 lớp) hoặc `models/Maize`. | `models/Maize`<br>(Ưu tiên) / `Model tong` | `DIAGNOSIS_AVAILABLE` | **RỦI RO TRUNG BÌNH:** Nếu chạy `Model tong` sẽ bỏ sót sâu keo mùa thu (*Fall armyworm*) hoặc bọ xít lá ngô. | **PASS:** Ưu tiên nạp `models/Maize` (11 lớp). Chẩn đoán chính xác bệnh rỉ sắt/đốm xám. |
| **TC-08** | **Ảnh không phải lá cây**<br>Ảnh chụp mặt người, bàn phím máy tính, bàn ghế, chó mèo, xe máy. | Vật thể nhân tạo / Động vật / Không phải thực vật | Chặn ngay tại Chốt 1 (Tissue Gate) $\rightarrow$ Trả về `NOT_A_LEAF`. | Bị Leaf Gate chặn (đạt), nhưng nếu lọt thì `Model tong` đoán thành bệnh ngô/cà chua! | *Không có mô hình nào được phép chạy* | `NOT_A_LEAF` | **MẤT UY TÍN HỆ THỐNG:** Nếu AI chẩn đoán bàn phím máy tính bị "Bệnh đốm lá vi khuẩn", uy tín khoa học bằng 0. | **PASS:** $ExG \le 0$, ngắt ngay trong < 20ms, trả về mã HTTP `422`, `status: not_a_leaf`, không trừ quota. |
| **TC-09** | **Ảnh chất lượng kém**<br>Ảnh bị mờ nghiêm trọng (rung tay, out nét), chụp ban đêm thiếu sáng hoặc chói lóa. | Mô lá thật nhưng suy biến tín hiệu quang học | Chặn tại Chốt 1 (Quality Gate) $\rightarrow$ Yêu cầu chụp lại. | Từng có thể lọt vào mạng nếu ngưỡng mờ lỏng lẻo, sinh kết quả sai. | *Không có mô hình nào được phép chạy* | `IMAGE_QUALITY_LOW` | **RỦI RO BẮT BỆNH SAI:** Mô hình học sâu nhận diện vết nhiễu ảnh thành đốm bệnh vi khuẩn hoặc nấm mốc. | **PASS:** Laplacian $< 60$ hoặc Mean V $< 35$, trả về HTTP `422`, hướng dẫn bật đèn flash/giữ chắc tay, không trừ quota. |
| **TC-10** | **Ảnh nhiều lá đè nhau**<br>Chụp cả tán cây có 5-10 lá chen chúc, đan xen bóng đổ và nền trời. | Mô lá thật nhưng ranh giới đối tượng không rõ ràng | Chốt 2 cảnh báo vùng bệnh bất định $\rightarrow$ Hướng dẫn áp sát lá bệnh. | `Model tong` cộng dồn đặc trưng hỗn loạn, sinh điểm tự tin ảo trên vùng nền. | Chuyên biệt theo cây hoặc `Model tong` (có cờ cảnh báo) | `OOD_SUSPECTED` hoặc `DIAGNOSIS_UNCERTAIN` | **SAI LỆCH GRAD-CAM:** Grad-CAM kích hoạt vào khoảng trống giữa 2 lá hoặc cuống lá thay vì đốm bệnh. | **PASS:** Hệ thống gắn cờ cảnh báo ảnh nhiều lá, hạ độ tin cậy kết luận, yêu cầu chụp cận cảnh 1 lá bệnh. |
| **TC-11** | **Nền ruộng phức tạp**<br>Lá bệnh được cầm trên tay người nông dân, phía sau là đất sỏi, cỏ dại và ánh nắng gắt. | Môi trường thực địa tự nhiên (In-the-wild) | Chốt 1 phân đoạn mô lá chính, Chốt 2 xác nhận loài cây, Chốt 3 chẩn đoán. | Dễ bị nhiễu do màu da tay người hoặc cỏ dại xanh phía sau làm lệch Softmax. | Mô hình chuyên biệt tương ứng với cây trồng | `DIAGNOSIS_AVAILABLE`<br>(Kèm cờ khử nhiễu nền) | **ẢNH HƯỞNG BỞI NỀN ĐẤT:** Nếu mô hình học đặc trưng đất sỏi thay vì vết đốm trên phiến lá sẽ dẫn đến chẩn đoán sai. | **PASS:** Vùng chú ý Grad-CAM tập trung đúng vào phiến lá trên tay, không bị thu hút bởi da tay hay nền đất. |

---

## 3. QUY TRÌNH VÀ CƠ CHẾ THỰC THI KIỂM THỬ KHÔNG CHI PHÍ (0 VND BENCHMARK)

1. **Bộ dữ liệu kiểm thử nội bộ (Local Fixtures):**
   * Sử dụng tập ảnh thực địa đã lưu trong workspace:
     * `field_1793374087037_1a78f2_coffee.jpg` (Ảnh thực địa lá Cà phê Gia Lai).
     * `5_non_leaf.jpg` (Ảnh nhân tạo non-leaf).
     * `11_multiple_leaves.jpg` (Ảnh tán cây nhiều lá chồng lấn).
     * `data/organized/Pepper/Bell_Bacterial_Spot/` (Tập ảnh ớt chuông kiểm chứng).
   * Tạo các ca suy biến quang học nhân tạo (mờ Gaussian, giảm sáng gamma) bằng script Python cục bộ để kiểm tra `IMAGE_QUALITY_LOW` mà không tốn chi phí thu thập.
2. **Môi trường thực thi:**
   * Kiểm thử ngoại tuyến (Offline unit/integration tests) thông qua virtual environment có sẵn: `.venv\Scripts\python.exe`.
   * Kiểm thử mô phỏng Google Colab Free (T4 GPU / CPU runtime).
   * Không sử dụng bất kỳ Cloud GPU, API bên thứ ba, hay hạ tầng tính phí nào.
