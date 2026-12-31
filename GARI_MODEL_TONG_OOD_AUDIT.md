# GARI — BÁO CÁO KIỂM TOÁN NGUY CƠ OUT-OF-DISTRIBUTION (OOD)
## VÀ HIỆN TƯỢNG ẢO GIÁC TỰ TIN TRÊN MODEL TỔNG

**Mô hình:** `Model tong (ViT-Base PlantVillage)`  
**Dự án:** Gari — AI Plant Disease Diagnosis  
**Workspace:** `D:\leaf-diseases-detector-main`  
**Tiêu chuẩn thực thi:** STRICTLY INFERENCE ONLY — CHỨNG CỨ THỰC NGHIỆM

---

## 1. ĐIỀU TRA ĐỘC LẬP HAI TRƯỜNG HỢP ẢO GIÁC NGUY HIỂM `[LOCAL VERIFIED]`

Trong vòng kiểm thử thực tế trước, hai trường hợp ảnh phức tạp đã cho ra kết quả dự đoán với điểm số Softmax cao bất thường:

### Trường hợp 1: Lá cà phê thực địa (`field_1793374087037_1a78f2_coffee.jpg`)
- **Nguồn ảnh:** Thư mục `data/field_dataset/images/`.
- **Hồ sơ lâm sàng xác thực (Ground Truth):** Trích xuất từ tệp kiểm định nông học `data/field_dataset/field_annotations.json`:
  - Loài cây: **Cà phê (*Coffea canephora / arabica*)**.
  - Bệnh lý: **Bệnh gỉ sắt cà phê (*Hemileia vastatrix*)**.
  - Địa điểm thu thập: Huyện Cư M'gar, Tỉnh Đắk Lắk (Tây Nguyên).
  - Trạng thái kiểm định: `is_verified: True`, `confidence_level: field_verified`. Đã được Kỹ sư Đan Huỳnh xác nhận lâm sàng thực địa.
- **Kết quả `Model tong` dự đoán:**
  - Nhãn Top 1: **`Potato___Early_blight` (Bệnh đốm vòng / sương mai sớm trên khoai tây)**.
  - Điểm số Softmax thô: **98.37%**!
  - Cờ bất định: `is_uncertain = False` (Mô hình cực kỳ tự tin!).
- **Phân tích nguyên nhân gốc rễ (Root Cause Analysis):**
  1. **Thiếu lớp Cà phê:** `Model tong` chỉ được huấn luyện trên 14 loài cây của PlantVillage, hoàn toàn không có lớp Cà phê hay bệnh gỉ sắt cà phê.
  2. **Bẫy ép Softmax (Closed-Set Softmax Trap):** Hàm Softmax bắt buộc phân bổ tổng xác suất bằng $1.0$ trên 38 lớp có sẵn.
  3. **Tương đồng đặc trưng thị giác (Visual Feature Overlap):** Vết nấm gỉ sắt màu cam-nâu trên phiến lá cà phê có hình thái đốm hoại tử tương đồng về mặt không gian với vết đốm vòng (*Alternaria solani*) trên lá khoai tây trong tập dữ liệu phòng thí nghiệm PlantVillage. Mô hình ViT trích xuất đặc trưng đốm bệnh và gán ngay vào lớp Khoai tây với xác suất áp đảo $98.37\%$.
  4. **Hệ quả thực tế:** Nếu người nông dân Đắk Lắk chụp lá cà phê bị gỉ sắt đưa vào `Model tong`, hệ thống sẽ trả về chẩn đoán: *"Khoai tây bị bệnh đốm vòng (98.37%)"* kèm hướng dẫn dùng thuốc cho khoai tây. Đây là **sai lầm nghiêm trọng trong chẩn đoán nông học**.

---

### Trường hợp 2: Ảnh nhiều lá cây chồng lấn (`11_multiple_leaves.jpg`)
- **Nguồn ảnh:** Thư mục `data/test_samples_17/11_multiple_leaves.jpg` (kích thước $512 \times 256$).
- **Ground Truth:** **`UNKNOWN`** (Tệp kiểm thử chất lượng góc chụp trong repository, không có hồ sơ giải phẫu thực vật hay nhãn bệnh kèm theo).
- **Kết quả `Model tong` dự đoán:**
  - Nhãn Top 1: **`Tomato___Early_blight` (Bệnh đốm vòng cà chua)**.
  - Điểm số Softmax thô: **97.67%**!
  - Cờ bất định: `is_uncertain = False`.
- **Phân tích nguyên nhân gốc rễ:**
  - Vùng giao thoa và bóng đổ giữa nhiều phiến lá xếp chồng tạo ra các đường viền tối màu đồng tâm. Mạng ViT nhầm lẫn các đường viền bóng đổ này với vân đồng tâm đặc trưng của đốm vòng cà chua, đưa ra kết quả tự tin sai lệch $97.67\%$.

---

## 2. MA TRẬN ĐÁNH GIÁ NGUY CƠ OOD TRÊN 9 NHÓM ĐỐI TƯỢNG THỰC TẾ

| Nhóm đối tượng kiểm thử | Khả năng vượt qua Leaf Gate | Hành vi của `Model tong` | Nguy cơ chẩn đoán sai | Mức độ nghiêm trọng |
| :--- | :---: | :--- | :--- | :---: |
| **1. Lá Cà phê (Coffee)** | **CHO QUA** (`LEAF_VALID`) | Dự đoán bừa sang Khoai tây / Cà chua | **100% SAI**. Cực kỳ nguy hiểm do điểm số giả cao ($>98\%$). | 🔴 **CRITICAL** |
| **2. Lá Hồ tiêu (Black Pepper)** | **CHO QUA** (`LEAF_VALID`) | Nhầm sang Ớt ngọt (`Pepper,_bell`) hoặc Táo | **100% SAI**. Nhầm lẫn giữa 2 loài thực vật khác họ hoàn toàn. | 🔴 **CRITICAL** |
| **3. Lá Lúa nước (Rice)** | **CHO QUA** (`LEAF_VALID`) | Dự đoán bừa sang Ngô (`Corn_(maize)`) do cùng họ cỏ | **100% SAI**. Nhầm bệnh đạo ôn / bạc lá lúa sang gỉ sắt ngô. | 🔴 **CRITICAL** |
| **4. Lá Sầu riêng (Durian)** | **CHO QUA** (`LEAF_VALID`) | Dự đoán bừa sang Đào, Cam hoặc Cà chua | **100% SAI**. Gán bệnh cây ôn đới cho cây nhiệt đới. | 🔴 **CRITICAL** |
| **5. Lá Ớt ngọt (Bell pepper)**| **CHO QUA** (`LEAF_VALID`) | Chẩn đoán đốm vi khuẩn hoặc lá khỏe mạnh | **ĐÚNG MIỀN DỮ LIỆU**. Nằm trong 38 lớp huấn luyện. | 🟢 **SAFE** |
| **6. Nhiều lá chồng lấn** | **CHO QUA** (`LEAF_VALID`) | Bị nhiễu bóng đổ, gán bừa một lớp với điểm cao | **NGUY CƠ CAO**. Mất khả năng cô lập vết bệnh đơn lẻ. | 🟡 **HIGH RISK** |
| **7. Nền phức tạp thực địa** | **CHO QUA** (`LEAF_VALID`) | Bị nhiễu bởi đất, cỏ dại, ánh sáng mặt trời | **NGUY CƠ TRƯỢT PHÂN PHỐI** so với lab PlantVillage. | 🟡 **HIGH RISK** |
| **8. Không thuộc PlantVillage**| **CHO QUA** (`LEAF_VALID`) | Luôn ép vào 1 trong 14 loài cây có sẵn | **100% ẢO GIÁC**. Mô hình không có cơ chế từ chối. | 🔴 **CRITICAL** |
| **9. Đồ vật phi thực vật** | **BỊ CHẶN** (`NOT_A_LEAF`) | Không được gọi (hoặc điểm số cực thấp $<7\%$) | **ĐÃ KIỂM SOÁT** nhờ Optical Botanical Leaf Gate. | 🟢 **CONTROLLED** |

---

## 3. GIỚI HẠN CỐT LÕI CỦA CỔNG LEAF GATE VÀ ĐIỂM SỐ SOFTMAX

### A. Cổng Leaf Gate có phân biệt được loài cây không?
- **HOÀN TOÀN KHÔNG.**
- `validate_leaf_gate` là một thuật toán tiền lọc quang học dựa trên các dải màu thực vật ($ExG = 2G - R - B$, diệp lục xanh, vàng úa, nâu hoại tử).
- Nó chỉ trả lời được câu hỏi: *"Vật thể trong ảnh có phải là mô thực vật/lá cây hay không?"*.
- Nó **KHÔNG THỂ** phân biệt được đây là lá cà phê, lá sầu riêng, lá hồ tiêu hay lá cà chua. Do đó:
  $$\text{Leaf Gate PASS} \not\equiv \text{Diagnosis Valid}$$

### B. Nguy cơ từ điểm số Softmax chưa hiệu chuẩn (Uncalibrated Scores)
- Mạng Vision Transformer (ViT) sau khi huấn luyện bằng hàm mất mát Cross-Entropy thường gặp hiện tượng **Overconfident Miscalibration**: Phân phối xác suất bị đẩy cực đoan về $0.0$ hoặc $1.0$.
- Các ngưỡng như $0.45$ hay $0.60$ trong code chỉ là các giá trị kinh nghiệm (heuristic), hoàn toàn **chưa được hiệu chuẩn qua các phương pháp khoa học** như Temperature Scaling hay Platt Scaling trên tập kiểm thử ngoài phân phối (OOD).
- Một điểm số Softmax $98.37\%$ không có nghĩa là mô hình có xác suất đúng $98.37\%$ ngoài đời thực.

---

## 4. ĐỀ XUẤT GIẢI PHÁP GIẢM THIỂU RỦI RO (KHÔNG HUẤN LUYỆN MODEL MỚI)

Để ngăn chặn triệt để hiện tượng đưa ra chẩn đoán giả tạo tự tin cho nông dân mà không cần huấn luyện lại mô hình, Gari cần áp dụng 3 chốt chặn kiến trúc:

1. **Chốt chặn 1 — Bắt buộc xác thực loài cây trước khi suy luận (Mandatory Crop Gate):**
   - Không cho phép người dùng đưa ảnh vào mà không khai báo loài cây, hoặc bắt buộc chạy qua mô hình nhận diện cây trồng (Crop Detector) trước.
   - Nếu cây trồng được xác định là Cà phê, Hồ tiêu, Lúa, Sầu riêng $\rightarrow$ **LẬP TỨC TỪ CHỐI** gọi `Model tong`. Trả về trạng thái `UNSUPPORTED_CROP` và hướng dẫn chuyển sang mô hình chuyên sâu tương ứng.
2. **Chốt chặn 2 — Ngưỡng Entropy phân phối Softmax (Entropy Thresholding):**
   - Tính toán độ hỗn loạn Shannon Entropy trên 38 lớp:
     $$H(p) = -\sum_{i=1}^{38} p_i \ln(p_i)$$
   - Trên ảnh OOD, entropy thường cao hoặc biên chênh lệch giữa các lớp có tính chất bất thường. Kết hợp kiểm tra biên chênh lệch (Margin Check) giữa Top 1 và Top 2.
3. **Chốt chặn 3 — Khuyến cáo minh bạch trên giao diện:**
   - Khi hiển thị kết quả từ `Model tong`, hệ thống phải ghi rõ: *"Mô hình chỉ hỗ trợ sàng lọc trên 14 loài cây đóng của PlantVillage. Không áp dụng cho Cà phê, Hồ tiêu, Lúa và Sầu riêng."*
