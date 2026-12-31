# GARI — MA TRẬN PHÂN ĐỊNH TRẠNG THÁI VÀ ĐỘ GIÁ TRỊ CHẨN ĐOÁN
## (DIAGNOSIS VALIDITY & STATE TRANSITION MATRIX)

**Dự án:** Gari — AI Plant Disease Diagnosis  
**Mục tiêu:** Thiết lập ranh giới trạng thái rõ ràng giữa các tầng lọc dữ liệu, ngăn chặn việc ngộ nhận giữa "Chất lượng ảnh đạt" với "Chẩn đoán chính xác".  
**Workspace:** `D:\leaf-diseases-detector-main`  
**Chế độ:** STRICTLY INFERENCE ONLY — EVIDENCE-BASED ARCHITECTURE

---

## 1. NGUYÊN TẮC BẤT DI BẤT DỊCH TRONG CHẨN ĐOÁN NÔNG NGHIỆP

```
[QUY TẮC 1]: Leaf Gate PASS  ≠  Diagnosis PASS
              (Ảnh là lá cây thật KHÔNG đồng nghĩa với việc bệnh chẩn đoán là đúng)

[QUY TẮC 2]: Softmax Score   ≠  Accuracy Probability
              (Điểm số toán học 98% KHÔNG phải là độ chính xác 98% ngoài thực địa)

[QUY TẮC 3]: High Raw Score  ≠  Correct Prediction
              (Lá cà phê vẫn nhận được điểm số 98.37% cho bệnh khoai tây do bẫy Softmax đóng)
```

---

## 2. MA TRẬN 7 TRẠNG THÁI HỆ THỐNG (STATE SPECIFICATION)

Hệ thống phân định rạch ròi 7 trạng thái vận hành từ tầng tiếp nhận ảnh đến tầng kết luận:

| Mã trạng thái | Tên trạng thái | Điều kiện kích hoạt | Hành động của Hệ thống | Thông báo cho Người nông dân |
| :---: | :--- | :--- | :--- | :--- |
| **S1** | **`NOT_A_LEAF`** | `validate_leaf_gate` phát hiện tỷ lệ mô thực vật $< 6\%$, hoặc bề mặt xanh dương nhân tạo $> 40\%$, hoặc da người $> 38\%$. | **Chặn ngay lập tức.** Bỏ qua toàn bộ mô hình AI. Không trừ quota. | *"Ảnh này không có lá cây phù hợp để chẩn đoán. Hãy tải ảnh chụp một chiếc lá."* |
| **S2** | **`IMAGE_QUALITY_LOW`** | Độ sáng cực đoan (Luminance $< 16$ hoặc $> 250$), độ mờ nghiêm trọng (Laplacian variance $< 8.0$), độ lệch màu $< 5.0$. | **Chặn ngay lập tức.** Bỏ qua toàn bộ mô hình AI. Không trừ quota. | *"Ảnh chưa đủ rõ để kiểm tra. Hãy chụp gần hơn, đủ sáng và giữ lá trong khung hình."* |
| **S3** | **`LEAF_VALID`** | Vượt qua Leaf Gate (Tỷ lệ mô thực vật $\ge 6\%$, độ nét đạt chuẩn). | Chuyển sang bước xác thực loài cây (Crop Validation). | Đang phân tích loài cây trồng... |
| **S4** | **`UNSUPPORTED_CROP`** | Lá cây thuộc loài nằm ngoài 14 cây PlantVillage (Ví dụ: Cà phê, Hồ tiêu, Lúa, Sầu riêng, Cao su). | **TỪ CHỐI CHẨN ĐOÁN BẰNG MODEL TONG.** Chuyển sang mô hình chuyên sâu nếu có. | *"Loài cây này hiện chưa được hỗ trợ bởi mô hình tổng hợp. Vui lòng chọn mô hình chuyên sâu tương ứng."* |
| **S5** | **`OOD_SUSPECTED`** | Lá thuộc cây được hỗ trợ nhưng chụp trong điều kiện trượt phân phối (Nhiều lá chồng lấn, nền đất phức tạp, nắng gắt). | Cảnh báo rủi ro nhiễu nền, yêu cầu xác nhận trước khi tin cậy kết quả. | *"Ảnh chụp có nhiều chi tiết nền phức tạp hoặc nhiều lá. Kết quả có thể bị ảnh hưởng bởi bóng đổ."* |
| **S6** | **`DIAGNOSIS_UNCERTAIN`** | Mô hình chạy xong nhưng điểm Softmax thô $< 35\%$ hoặc độ chênh lệch giữa Top 1 và Top 2 $< 0.08$ (khi Top 1 $< 50\%$). | Gắn cờ bất định, liệt kê 3 bệnh có khả năng cao nhất để tham khảo. | *"Hệ thống chưa đủ tự tin để đưa ra kết luận chắc chắn. Hãy tham khảo cán bộ nông nghiệp địa phương."* |
| **S7** | **`DIAGNOSIS_AVAILABLE`** | Lá đơn lẻ, cây thuộc 14 loài PlantVillage, ảnh rõ nét, điểm Softmax thô $\ge 45\%$, biên an toàn lớn. | **Trả về kết quả chẩn đoán chính thức** kèm phác đồ điều trị và biện pháp phòng ngừa. | Hiển thị tên bệnh, triệu chứng, nguyên nhân và biện pháp xử lý. |

---

## 3. SƠ ĐỒ LUỒNG CHUYỂN TRẠNG THÁI (STATE TRANSITION FLOWCHART)

```mermaid
flowchart TD
    A["Ảnh người dùng tải lên"] --> B{"1. Leaf Gate Check<br>(validate_leaf_gate)"}
    
    B -->|"Tỷ lệ mô < 6% / Bề mặt nhân tạo"| S1["S1: NOT_A_LEAF<br>(Từ chối & Dừng)"]
    B -->|"Ảnh tối / Mờ rung tay"| S2["S2: IMAGE_QUALITY_LOW<br>(Từ chối & Dừng)"]
    B -->|"Đạt chuẩn sắc tố thực vật"| S3["S3: LEAF_VALID"]
    
    S3 --> C{"2. Crop Scope Check<br>(Thuộc 14 cây PlantVillage?)"}
    
    C -->|"Cà phê, Hồ tiêu, Lúa, Sầu riêng..."| S4["S4: UNSUPPORTED_CROP<br>(TỪ CHỐI GỌI MODEL TONG)"]
    C -->|"Cà chua, Ớt ngọt, Ngô, Khoai tây..."| D{"3. Context Check<br>(Ảnh đơn lá hay phức tạp?)"}
    
    D -->|"Nhiều lá / Nền phức tạp"| S5["S5: OOD_SUSPECTED<br>(Kích hoạt cảnh báo nhiễu)"]
    D -->|"Lá đơn phân giải tốt"| E["Chạy suy luận ViT (Model tong)"]
    S5 --> E
    
    E --> F{"4. Softmax Confidence Check"}
    F -->|"Điểm < 35% hoặc Margin < 0.08"| S6["S6: DIAGNOSIS_UNCERTAIN<br>(Cờ bất định)"]
    F -->|"Điểm >= 45% & Biên an toàn cao"| S7["S7: DIAGNOSIS_AVAILABLE<br>(Chẩn đoán thành công)"]
```

---

## 4. NHỮNG TRƯỜNG HỢP GARI BẮT BUỘC PHẢI TỪ CHỐI ĐƯA RA CHẨN ĐOÁN

Dựa trên kết quả kiểm toán lâm sàng và OOD, hệ thống Gari **BẮT BUỘC PHẢI TỪ CHỐI** đưa ra kết luận chẩn đoán trong các trường hợp sau:

1. **Từ chối ngay ở Cổng tiếp nhận:**
   - Ảnh chụp người, động vật, máy móc, đồ vật sinh hoạt hoặc bề mặt tường/bàn ghế (`NOT_A_LEAF`).
   - Ảnh chụp ban đêm không bật đèn flash, ảnh bị nhòe chuyển động không nhìn rõ gân lá (`IMAGE_QUALITY_LOW`).
2. **Từ chối ở Cổng phạm vi cây trồng (Crop Gate):**
   - Người dùng tải ảnh lá **Cà phê, Hồ tiêu, Lúa nước, Sầu riêng, Cao su, Điều, Chè** vào module chạy `Model tong`. Mọi kết quả do `Model tong` xuất ra cho các cây này đều là giả tạo do bẫy Softmax đóng.
3. **Từ chối kết luận khẳng định ở Cổng độ tin cậy:**
   - Kết quả dự đoán có điểm số Softmax thô $< 35\%$.
   - Ảnh chụp có nhiều lá chồng lấn tạo bóng đen đồng tâm (`OOD_SUSPECTED`). Hệ thống chỉ cung cấp thông tin ở mức độ "Tham khảo", không đưa ra phác đồ phun thuốc hóa học.
