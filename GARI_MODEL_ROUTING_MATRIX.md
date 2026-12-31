# MA TRẬN ĐỊNH TUYẾN MÔ HÌNH VÀ RANH GIỚI BỆNH LÝ — GARI MODEL ROUTING MATRIX

> **Dự án:** Gari — AI Plant Disease Diagnosis  
> **Workspace:** `D:\leaf-diseases-detector-main`  
> **Chế độ:** STRICTLY PRODUCTION ARCHITECTURE SPECIFICATION  
> **Ngân sách:** Exactly 0 VND  
> **Phiên bản:** 1.0 (Clinical Diagnostic Standard)

---

## 1. NGUYÊN TẮC PHÂN ĐỊNH RANH GIỚI BỆNH HỌC (CLINICAL PATHOLOGY BOUNDARIES)

Hệ thống chẩn đoán của Gari thiết lập 3 nguyên tắc phân định nghiêm ngặt:
1. **Chuyên biệt hóa tuyệt đối (Strict Specialization):**  
   Mỗi loài cây trồng mục tiêu được bảo vệ và chẩn đoán bởi một mô hình thị giác chuyên biệt (Specialist Model) đã được tối ưu hóa đặc trưng sinh học riêng.
2. **Cấm tuyệt đối suy luận chéo OOD (Zero Cross-Inference on OOD Crops):**  
   Các loài cây không có trong tập huấn luyện của một mô hình (đặc biệt là 4 cây chủ lực: Cà phê, Hồ tiêu, Lúa, Sầu riêng đối với `Model tong`) tuyệt đối không được phép nạp vào mạng nơ-ron đó để dự đoán bệnh.
3. **Minh bạch về giới hạn nhãn (Label Transparency):**  
   Phân biệt rõ ràng giữa các loài cùng tên thông thường (như Hồ tiêu vs Ớt, Ớt chuông vs Ớt cay) để tránh ngộ nhận bệnh học và sai sót phác đồ điều trị.

---

## 2. MA TRẬN ĐỊNH TUYẾN CHO 7 CÂY TRỒNG ƯU TIÊN (PRIORITY CROPS MATRIX)

| STT | Loài cây (Tên Việt / Anh) | Danh pháp khoa học & Họ thực vật | Checkpoint trên đĩa (`models/`) | Kiến trúc mạng & Accuracy | Số lớp bệnh lý | Được phép gọi `Model tong`? | Xử lý an toàn khi người dùng chọn |
| :---: | :--- | :--- | :--- | :--- | :---: | :---: | :--- |
| **1** | **Cà phê**<br>*(Coffee)* | *Coffea canephora* / *arabica*<br>(Họ Thiến thảo - Rubiaceae) | `models/Coffee/model.safetensors` | ConvNeXt-Small<br>(Acc: 94.66%) | **7 lớp** | **TUYỆT ĐỐI CẤM**<br>(0 lớp trong Model tong) | Nạp `models/Coffee`, suy luận 7 lớp bệnh cà phê + Grad-CAM. |
| **2** | **Hồ tiêu**<br>*(Black Pepper)* | *Piper nigrum*<br>(Họ Hồ tiêu - Piperaceae) | `models/Black_Pepper/model.safetensors` | ConvNeXt-Small<br>(Acc: 100.0%) | **3 lớp** | **TUYỆT ĐỐI CẤM**<br>(0 lớp trong Model tong) | Nạp `models/Black_Pepper`, suy luận 3 lớp tiêu + Grad-CAM. |
| **3** | **Lúa nước**<br>*(Rice)* | *Oryza sativa*<br>(Họ Hòa thảo - Poaceae) | `models/Rice/model.safetensors` | ConvNeXt-Small<br>(Acc: 93.54%) | **14 lớp** | **TUYỆT ĐỐI CẤM**<br>(0 lớp trong Model tong) | Nạp `models/Rice`, suy luận 14 lớp bệnh lúa + Grad-CAM. |
| **4** | **Sầu riêng**<br>*(Durian)* | *Durio zibethinus*<br>(Họ Cẩm quỳ - Malvaceae) | *Chưa có checkpoint*<br>(`has_disease_model: False`) | *Không có* | **0 lớp** | **TUYỆT ĐỐI CẤM**<br>(0 lớp trong Model tong) | Chặn ngay tại Crop Scope Gate $\rightarrow$ Trả về `UNSUPPORTED_CROP`. |
| **5** | **Cà chua**<br>*(Tomato)* | *Solanum lycopersicum*<br>(Họ Cà - Solanaceae) | `models/Tomato/model.safetensors` | ConvNeXt-Small<br>(Acc: 93.43%) | **13 lớp** | **DỰ PHÒNG**<br>(Model tong có 10 lớp) | **Ưu tiên nạp `models/Tomato`** (13 lớp chuyên sâu). Không dùng Model tong trừ khi có yêu cầu benchmark. |
| **6a** | **Ớt chuông**<br>*(Bell Pepper)* | *Capsicum annuum var. grossum*<br>(Họ Cà - Solanaceae) | `models/Model tong/model.safetensors` | ViT-Base<br>(PlantVillage) | **2 lớp** | **ĐƯỢC PHÉP**<br>(Là 2 lớp gốc) | Nạp `Model tong`, chỉ mở 2 lớp: `Bacterial_spot` và `healthy`. |
| **6b** | **Ớt cay / Chỉ thiên**<br>*(Hot Chili)* | *Capsicum frutescens / annuum*<br>(Họ Cà - Solanaceae) | *Chưa có checkpoint riêng* | *Không có* | **0 lớp** | **NGHIÊM CẤM**<br>(Thiếu thán thư, héo xanh) | Cảnh báo giới hạn nhãn hoặc chuyển sang `UNSUPPORTED_CROP` nếu phát hiện triệu chứng thán thư. |
| **7** | **Ngô / Bắp**<br>*(Maize / Corn)* | *Zea mays*<br>(Họ Hòa thảo - Poaceae) | `models/Maize/model.safetensors` | ConvNeXt-Small<br>(Acc: 92.90%) | **11 lớp** | **DỰ PHÒNG**<br>(Model tong có 4 lớp) | **Ưu tiên nạp `models/Maize`** (11 lớp sâu bệnh). Không dùng Model tong trừ khi có yêu cầu benchmark. |

---

## 3. PHÂN TÍCH BA RANH GIỚI BỆNH HỌC NGUY HIỂM NHẤT

### 3.1. Ranh giới 1: Hồ tiêu (Piper nigrum) vs Ớt (Capsicum spp.)
* **Vấn đề từ vựng tiếng Anh:** Từ `"pepper"` trong tiếng Anh thường bị các mô hình AI hoặc lập trình viên dịch máy hiểu là ớt chuông (`Pepper,_bell`). Trong khi đó tại Tây Nguyên và Đông Nam Bộ, nông dân nói "tiêu" là nói đến **Hồ tiêu** (*Piper nigrum*).
* **Khác biệt sinh học:**
  * Hồ tiêu là loài thân leo thân gỗ lâu năm thuộc họ *Piperaceae*. Bệnh phổ biến là bệnh chết nhanh (*Phytophthora capsici*), chết chậm (*Meloidogyne* kết hợp nấm rễ), và vàng lá do virus đốm lá tiêu (*yellow mottle virus*).
  * Ớt chuông là cây thân thảo hàng năm thuộc họ *Solanaceae*.
* **Hành vi bắt buộc của Router:**
  * Nếu người dùng nhập `"tiêu"`, `"hồ tiêu"`, `"black pepper"`, router **BẮT BUỘC** trỏ về `models/Black_Pepper`.
  * **CẤM TUYỆT ĐỐI** để lọt từ khóa `"pepper"` sang `Model tong` (`Pepper,_bell`).

### 3.2. Ranh giới 2: Ớt chuông (Bell Pepper) vs Ớt cay Việt Nam (Hot Chili)
* **Vấn đề tập dữ liệu PlantVillage:**
  * PlantVillage chỉ thu thập dữ liệu về ớt ngọt / ớt chuông trồng trong nhà kính tại Bắc Mỹ/Châu Âu, gồm duy nhất 2 nhãn: `Pepper,_bell___Bacterial_spot` (Đốm lá vi khuẩn do *Xanthomonas*) và `Pepper,_bell___healthy` (Khỏe mạnh).
* **Thực tế nông nghiệp Việt Nam:**
  * Người nông dân chủ yếu trồng ớt chỉ thiên, ớt hiểm, ớt sừng.
  * Hai bệnh tàn phá nặng nề nhất là:
    1. **Bệnh thán thư ớt** (*Colletotrichum capsici / gloeosporioides*): Gây thối đốm lõm hình đồng tâm trên quả và đốm lá.
    2. **Bệnh héo xanh vi khuẩn** (*Ralstonia solanacearum*): Gây héo rũ toàn bộ cây khi lá vẫn còn xanh.
* **Hậu quả nếu ép vào `Model tong`:**
  * Một lá ớt chỉ thiên bị bệnh thán thư đưa vào `Model tong` sẽ bị ép dự đoán thành `Bacterial_spot` (Đốm lá vi khuẩn) hoặc `healthy`!
  * Nông dân sẽ đi mua thuốc kháng khuẩn (gốc đồng, Streptomycin) thay vì thuốc trừ nấm thán thư (Azoxystrobin, Difenoconazole), dẫn đến mất trắng cả vụ ớt!
* **Quy chuẩn kiến trúc:**
  * Đổi tên nhãn hiển thị rõ ràng: `Ớt chuông (Pepper bell)`.
  * Khi người dùng chọn `Ớt cay / Ớt chỉ thiên`, hệ thống thông báo minh bạch: *"Mô hình hiện tại chỉ hỗ trợ kiểm tra Đốm vi khuẩn trên ớt chuông, chưa hỗ trợ bệnh thán thư trên ớt cay."*

### 3.3. Ranh giới 3: Sầu riêng (Durio zibethinus) — "Vua cây ăn trái"
* **Hiện trạng trong kho mô hình Gari:**
  * `models/` hoàn toàn **CHƯA CÓ** thư mục `Durian` hoặc checkpoint bệnh sầu riêng.
  * Trong `gari_crop_registry.py` và `gari_inference_engine.py`, Sầu riêng được khai báo với `has_disease_model: False`.
* **Rủi ro OOD:**
  * Lá sầu riêng có mặt dưới màu vàng đồng / ánh bạc đặc trưng do lớp vảy hình sao (*scaly trichomes*).
  * Nếu đưa lá sầu riêng vào `Model tong`, màu vàng đồng này sẽ bị mạng ViT nhận nhầm là lá đào bị xoăn (*Peach___bacterial_spot*), lá khoai tây bị cháy, hoặc lá cà chua bị rỉ sắt.
* **Quy chuẩn kiến trúc:**
  * Ngay khi `crop_id == "durian"`, hệ thống kích hoạt cơ chế ngắt sớm (Early Termination) tại Chốt 2, trả về trạng thái `UNSUPPORTED_CROP` với mã `HTTP 200` (hoặc `422` nếu gọi API phân loại):
    ```json
    {
      "success": true,
      "status": "unsupported_crop",
      "validation_state": "UNSUPPORTED_CROP",
      "crop_id": "durian",
      "crop_name_vi": "Sầu riêng",
      "disease_id": null,
      "prediction": "Chưa có mô hình bệnh lý sầu riêng",
      "message": "Cây sầu riêng hiện chưa có mô hình chẩn đoán bệnh cục bộ trên hệ thống Gari.",
      "quota_deducted": false
    }
    ```

---

## 4. CHI TIẾT DANH MỤC LỚP BỆNH TRONG TỪNG MÔ HÌNH CHUYÊN BIỆT

### 4.1. Mô hình Cà phê (`models/Coffee` — 7 lớp)
1. `Berry_blotch` — Bệnh đốm mắt chim / đốm vỏ quả cà phê
2. `Cercospora_brown_eye_spot` — Bệnh đốm mắt cua do nấm *Cercospora coffeicola*
3. `Healthy` — Lá cà phê khỏe mạnh bình thường
4. `Leaf_miner` — Sâu vẽ bùa / sâu đục lá cà phê
5. `Phoma` — Bệnh lở cổ rễ / đốm lá Phoma (*Phoma costaricensis*)
6. `Red_spider_mite` — Nhện đỏ hại cà phê (*Oligonychus coffeae*)
7. `Rust` — Bệnh rỉ sắt cà phê do nấm *Hemileia vastatrix*

### 4.2. Mô hình Hồ tiêu (`models/Black_Pepper` — 3 lớp)
1. `Healthy` — Lá tiêu khỏe mạnh bình thường
2. `leaf_blight` — Bệnh thán thư / cháy lá hồ tiêu (*Colletotrichum gloeosporioides*)
3. `yellow_mottle_virus` — Bệnh virus đốm vàng / khảm lá hồ tiêu (PYMV)

### 4.3. Mô hình Lúa nước (`models/Rice` — 14 lớp)
1. `Bacterial_blight` — Bệnh cháy bìa lá / bạc lá lúa (*Xanthomonas oryzae*)
2. `Bacterial_leaf_streak` — Bệnh sọc trong vi khuẩn (*Xanthomonas oryzicola*)
3. `Bacterial_panicle_blight` — Bệnh lem lép hạt do vi khuẩn (*Burkholderia glumae*)
4. `Blast` — Bệnh đạo ôn lá lúa (*Magnaporthe oryzae*)
5. `Brown_spot` — Bệnh đốm nâu (*Bipolaris oryzae*)
6. `Dead_heart` — Triệu chứng sâu đục thân gây dảnh héo / chết tim
7. `Downy_mildew` — Bệnh sương mai / hoa cúc lúa (*Sclerophthora macrospora*)
8. `Healthy` — Cây lúa khỏe mạnh
9. `Hispa` — Bọ gai cào lá lúa (*Dicladispa armigera*)
10. `Leaf_scald` — Bệnh khô vằn / bỏng lá (*Microdochium oryzae*)
11. `Narrow_brown_leaf_spot` — Bệnh đốm mắt cua / đốm sọc hẹp (*Cercospora janseana*)
12. `Neck_blast` — Bệnh đạo ôn cổ bông (*Magnaporthe oryzae*)
13. `Sheath_blight` — Bệnh đốm vằn hại lúa (*Rhizoctonia solani*)
14. `Tungro` — Bệnh vàng lụi / virus Tungro lúa (RTBV / RTSV)

### 4.4. Mô hình Cà chua (`models/Tomato` — 13 lớp)
1. `Bacterial_spot` — Đốm lá vi khuẩn (*Xanthomonas*)
2. `Early_blight` — Đốm vòng / cháy lá sớm (*Alternaria solani*)
3. `Fusarium_wilt` — Bệnh héo rũ nấm *Fusarium oxysporum*
4. `Healthy` — Cà chua khỏe mạnh
5. `Late_blight` — Bệnh mốc sương / cháy lá muộn (*Phytophthora infestans*)
6. `Leaf_miner` — Dòi đục lá cà chua (*Liriomyza*)
7. `Leaf_mold` — Nấm mốc lá cà chua (*Passalora fulva*)
8. `Mosaic_virus` — Virus khảm lá cà chua (ToMV)
9. `Septoria_leaf_spot` — Bệnh đốm đốm lá *Septoria lycopersici*
10. `Spider_mites` — Nhện đỏ hai chấm hại lá
11. `Target_spot` — Bệnh đốm mắt bò (*Corynespora cassiicola*)
12. `Verticillium_wilt` — Bệnh héo vàng do nấm *Verticillium*
13. `Yellow_leaf_curl_virus` — Virus xoăn vàng lá cà chua (TYLCV)

### 4.5. Mô hình Ngô (`models/Maize` — 11 lớp)
1. `Common_rust` — Bệnh rỉ sắt ngô (*Puccinia sorghi*)
2. `Fall_armyworm` — Sâu keo mùa thu (*Spodoptera frugiperda*)
3. `Grasshopper_damage` — Tác hại do cào cào / châu chấu ăn mép lá
4. `Gray_leaf_spot` — Bệnh đốm lá xám (*Cercospora zeae-maydis*)
5. `Healthy` — Cây ngô khỏe mạnh
6. `Holcus_leaf_spot` — Đốm lá vi khuẩn Holcus (*Pseudomonas syringae*)
7. `Leaf_beetle` — Bọ ánh kim ăn biểu bì lá ngô
8. `Maize_lethal_necrosis` — Bệnh hoại tử chết rụi ngô (MLND)
9. `Maize_streak_virus` — Virus sọc lá ngô (MSV)
10. `Northern_leaf_blight` — Bệnh cháy lá ngô lớn (*Exserohilum turcicum*)
11. `Smut` — Bệnh than ngô / bắp nghẽn (*Ustilago maydis*)
