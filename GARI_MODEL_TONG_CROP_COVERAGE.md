# GARI — BÁO CÁO PHẠM VI 38 LỚP & ĐỐI CHIẾU CÂY TRỒNG MỤC TIÊU
## (MODEL TONG CROP COVERAGE & LABEL SCOPE AUDIT)

**Mô hình:** `Model tong (ViT-Base PlantVillage)`  
**Checkpoint:** `models/Model tong/model.safetensors`  
**Mã băm SHA-256:** `bd8a34297aeb14dbc558e02474d8a4648cbb605cd6d3e9c61c49db5ed37c89f0`  
**Workspace:** `D:\leaf-diseases-detector-main`  
**Chế độ:** STRICTLY INFERENCE ONLY — 0 VND

---

## 1. DANH SÁCH TOÀN BỘ 38 LỚP PHÂN LOẠI TRÍCH XUẤT TỪ CHECKPOINT `[VERIFIED]`

Trích xuất trực tiếp từ `models/Model tong/config.json` (`id2label`):

| Class ID | Loài cây (Crop Name) | Tên bệnh gốc (PlantVillage Label) | Tên bệnh tiếng Việt (Gari Localization) | Trạng thái (Healthy / Diseased) | Nằm trong 14 loài PlantVillage? |
| :---: | :--- | :--- | :--- | :---: | :---: |
| **0** | Táo tây (Apple) | `Apple___Apple_scab` | Bệnh vảy táo (Apple scab) | Diseased | **CÓ** |
| **1** | Táo tây (Apple) | `Apple___Black_rot` | Bệnh thối đen trên táo | Diseased | **CÓ** |
| **2** | Táo tây (Apple) | `Apple___Cedar_apple_rust` | Bệnh rỉ sắt táo tuyết tùng | Diseased | **CÓ** |
| **3** | Táo tây (Apple) | `Apple___healthy` | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh | **Healthy** | **CÓ** |
| **4** | Việt quất (Blueberry) | `Blueberry___healthy` | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh | **Healthy** | **CÓ** |
| **5** | Anh đào (Cherry) | `Cherry_(including_sour)___Powdery_mildew` | Bệnh phấn trắng trên anh đào | Diseased | **CÓ** |
| **6** | Anh đào (Cherry) | `Cherry_(including_sour)___healthy` | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh | **Healthy** | **CÓ** |
| **7** | Ngô (Corn/Maize) | `Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot` | Bệnh đốm xám lá ngô (Cercospora) | Diseased | **CÓ** |
| **8** | Ngô (Corn/Maize) | `Corn_(maize)___Common_rust_` | Bệnh gỉ sắt thông thường trên ngô | Diseased | **CÓ** |
| **9** | Ngô (Corn/Maize) | `Corn_(maize)___Northern_Leaf_Blight` | Bệnh cháy lá ngô phương Bắc | Diseased | **CÓ** |
| **10** | Ngô (Corn/Maize) | `Corn_(maize)___healthy` | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh | **Healthy** | **CÓ** |
| **11** | Nho (Grape) | `Grape___Black_rot` | Bệnh thối đen quả nho | Diseased | **CÓ** |
| **12** | Nho (Grape) | `Grape___Esca_(Black_Measles)` | Bệnh Esca (Black Measles) trên nho | Diseased | **CÓ** |
| **13** | Nho (Grape) | `Grape___Leaf_blight_(Isariopsis_Leaf_Spot)` | Bệnh đốm lá Isariopsis trên nho | Diseased | **CÓ** |
| **14** | Nho (Grape) | `Grape___healthy` | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh | **Healthy** | **CÓ** |
| **15** | Cam (Orange) | `Orange___Haunglongbing_(Citrus_greening)` | Bệnh vàng lá gân xanh (Huanglongbing) | Diseased | **CÓ** |
| **16** | Đào (Peach) | `Peach___Bacterial_spot` | Bệnh đốm vi khuẩn trên đào | Diseased | **CÓ** |
| **17** | Đào (Peach) | `Peach___healthy` | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh | **Healthy** | **CÓ** |
| **18** | Ớt ngọt (Bell Pepper) | `Pepper,_bell___Bacterial_spot` | Bệnh đốm vi khuẩn trên ớt ngọt | Diseased | **CÓ** |
| **19** | Ớt ngọt (Bell Pepper) | `Pepper,_bell___healthy` | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh | **Healthy** | **CÓ** |
| **20** | Khoai tây (Potato) | `Potato___Early_blight` | Bệnh đốm vòng / sương mai sớm khoai tây | Diseased | **CÓ** |
| **21** | Khoai tây (Potato) | `Potato___Late_blight` | Bệnh mốc sương / sương mai muộn khoai tây | Diseased | **CÓ** |
| **22** | Khoai tây (Potato) | `Potato___healthy` | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh | **Healthy** | **CÓ** |
| **23** | Mâm xôi (Raspberry) | `Raspberry___healthy` | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh | **Healthy** | **CÓ** |
| **24** | Đậu nành (Soybean) | `Soybean___healthy` | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh | **Healthy** | **CÓ** |
| **25** | Bí đỏ (Squash) | `Squash___Powdery_mildew` | Bệnh phấn trắng trên bí đỏ | Diseased | **CÓ** |
| **26** | Dâu tây (Strawberry) | `Strawberry___Leaf_scorch` | Bệnh cháy mép lá dâu tây | Diseased | **CÓ** |
| **27** | Dâu tây (Strawberry) | `Strawberry___healthy` | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh | **Healthy** | **CÓ** |
| **28** | Cà chua (Tomato) | `Tomato___Bacterial_spot` | Bệnh đốm vi khuẩn trên cà chua | Diseased | **CÓ** |
| **29** | Cà chua (Tomato) | `Tomato___Early_blight` | Bệnh đốm vòng / sương mai sớm cà chua | Diseased | **CÓ** |
| **30** | Cà chua (Tomato) | `Tomato___Late_blight` | Bệnh mốc sương / sương mai muộn cà chua | Diseased | **CÓ** |
| **31** | Cà chua (Tomato) | `Tomato___Leaf_Mold` | Bệnh đốm mốc lá cà chua | Diseased | **CÓ** |
| **32** | Cà chua (Tomato) | `Tomato___Septoria_leaf_spot` | Bệnh đốm lá Septoria trên cà chua | Diseased | **CÓ** |
| **33** | Cà chua (Tomato) | `Tomato___Spider_mites Two-spotted_spider_mite` | Nhện đỏ hai chấm hại lá cà chua | Diseased | **CÓ** |
| **34** | Cà chua (Tomato) | `Tomato___Target_Spot` | Bệnh đốm lá mục tiêu (Target Spot) | Diseased | **CÓ** |
| **35** | Cà chua (Tomato) | `Tomato___Tomato_Yellow_Leaf_Curl_Virus` | Bệnh virus xoăn vàng lá cà chua (TYLCV) | Diseased | **CÓ** |
| **36** | Cà chua (Tomato) | `Tomato___Tomato_mosaic_virus` | Bệnh virus khảm lá cà chua (ToMV) | Diseased | **CÓ** |
| **37** | Cà chua (Tomato) | `Tomato___healthy` | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh | **Healthy** | **CÓ** |

---

## 2. ĐỐI CHIẾU VỚI DANH SÁCH 7 CÂY TRỒNG MỤC TIÊU CỦA GARI `[VERIFIED]`

Đối chiếu trực tiếp với định nghĩa `PRIORITY_CROPS` trong `gari_inference_engine.py` (dòng 164-229):

| Cây trồng mục tiêu của Gari | Tên khoa học | Có lớp nào trong `Model tong` không? | Số lượng lớp trong `Model tong` | Mô hình thực tế Gari dùng trong Production | Đánh giá khả năng chẩn đoán bằng `Model tong` |
| :--- | :--- | :---: | :---: | :--- | :--- |
| **1. Cà phê (Coffee)** | *Coffea canephora / arabica* | **HOÀN TOÀN KHÔNG** | **0 lớp** | Mô hình riêng: `models/Coffee` (ConvNeXt-Small) | **TUYỆT ĐỐI KHÔNG DÙNG**. Mọi chẩn đoán cà phê bằng Model tong đều là ảo giác chéo (Hallucination). |
| **2. Hồ tiêu (Black Pepper)** | *Piper nigrum* | **HOÀN TOÀN KHÔNG** | **0 lớp** | Mô hình riêng: `models/Black_Pepper` (ConvNeXt-Small) | **TUYỆT ĐỐI KHÔNG DÙNG**. Hồ tiêu khác hoàn toàn ớt chuông (`Pepper,_bell`). |
| **3. Lúa nước (Rice)** | *Oryza sativa* | **HOÀN TOÀN KHÔNG** | **0 lớp** | Mô hình riêng: `models/Rice` (ConvNeXt-Small) | **TUYỆT ĐỐI KHÔNG DÙNG**. Model tong không có bất kỳ lớp lúa nào. |
| **4. Sầu riêng (Durian)** | *Durio zibethinus* | **HOÀN TOÀN KHÔNG** | **0 lớp** | Chưa có mô hình (`has_disease_model: False`) | **TUYỆT ĐỐI KHÔNG DÙNG**. Không có dữ liệu trong hệ thống. |
| **5. Cà chua (Tomato)** | *Solanum lycopersicum* | **CÓ** | **10 lớp** (Lớp 28 - 37) | Trong Production dùng `models/Tomato` (ConvNeXt) | **CÓ THỂ DÙNG THỬ NGHIỆM** với 9 bệnh phổ biến của cà chua. |
| **6. Ớt ngọt / Ớt chuông (Chili)**| *Capsicum annuum* | **CÓ** | **2 lớp** (Lớp 18 - 19) | Dùng chính `Model tong` (`disease_model_dir: "Model tong"`) | **ĐƯỢC HỖ TRỢ CHÍNH THỨC** cho đốm vi khuẩn và lá khỏe mạnh. |
| **7. Ngô / Bắp (Corn/Maize)** | *Zea mays* | **CÓ** | **4 lớp** (Lớp 7 - 10) | Trong Production dùng `models/Maize` (ConvNeXt) | **CÓ THỂ DÙNG THỬ NGHIỆM** cho 3 bệnh đốm xám, gỉ sắt, cháy lá. |

> [!CAUTION]
> **CẢNH BÁO NHẦM LẪN DANH PHÁP:**  
> Trong tiếng Anh, từ "Pepper" vừa có nghĩa là Hồ tiêu (*Piper nigrum* - dây leo hạt cay) vừa có nghĩa là Ớt ngọt / Ớt chuông (*Capsicum annuum* - cây thân thảo).  
> Tập dữ liệu PlantVillage đặt nhãn là `Pepper,_bell` (ớt chuông). **Model tong KHÔNG BAO GIỜ nhận diện được bệnh trên cây Hồ tiêu Tây Nguyên**. Nếu người dùng đưa lá hồ tiêu vào Model tong, mô hình sẽ gán bừa sang một cây khác.

---

## 3. KẾT LUẬN VỀ PHẠM VI SỬ DỤNG HỢP LỆ

1. `Model tong` **CHỈ HỖ TRỢ 3 TRONG SỐ 7 CÂY TRỒNG MỤC TIÊU CỦA GARI**: Cà chua (Tomato), Ớt ngọt (Bell pepper) và Ngô (Maize).
2. Đối với 4 cây trồng kinh tế chiến lược của Việt Nam: **Cà phê, Hồ tiêu, Lúa nước, Sầu riêng**, `Model tong` **HOÀN TOÀN KHÔNG CÓ KHẢ NĂNG CHẨN ĐOÁN**.
3. Việc tài liệu Gari có bảng ánh xạ `PLANTVILLAGE_CROP_MAP` chỉ phục vụ mục đích nhận diện và từ chối điều hướng sang mô hình cục bộ, không đồng nghĩa với việc `Model tong` tự chẩn đoán được các cây này.
