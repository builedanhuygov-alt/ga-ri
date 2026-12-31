# BÁO CÁO TOÀN DIỆN AUDIT CROP ROUTING & KIẾN TRÚC ĐỊNH TUYẾN GARI

> **Dự án:** Gari — AI Plant Disease Diagnosis  
> **Workspace:** `D:\leaf-diseases-detector-main`  
> **Chế độ:** STRICTLY AUDIT & ARCHITECTURAL REVIEW ONLY  
> **Chi phí thực hiện:** Exactly 0 VND  
> **Phiên bản tài liệu:** 1.0 (Production-Grade Audit)

---

## 1. TỔNG QUAN VÀ BỐI CẢNH

Gari định vị là hệ sinh thái chẩn đoán bệnh cây trồng thông minh tại Việt Nam với **7 loại cây trồng mục tiêu (Priority Crops)**:
1. Cà phê (*Coffea canephora / Coffea arabica*)
2. Hồ tiêu (*Piper nigrum*)
3. Lúa nước (*Oryza sativa*)
4. Sầu riêng (*Durio zibethinus*)
5. Cà chua (*Solanum lycopersicum*)
6. Ớt (*Capsicum annuum / Capsicum frutescens*)
7. Ngô / Bắp (*Zea mays*)

Báo cáo này kiểm toán độc lập toàn bộ mã nguồn xử lý định tuyến (routing), lựa chọn cây trồng, và các cổng kiểm soát đầu vào tại:
- `api_server.py`
- `gari_inference_engine.py`
- `gari_crop_registry.py`
- `gari_capability_registry.py`

Nhằm vạch rõ các lỗ hổng OOD (Out-Of-Distribution), rủi ro ngộ nhận loài cây, và bẫy xác thực vòng tròn (Circular Validation Trap).

---

## 2. KẾT QUẢ AUDIT CHI TIẾT THEO 5 CÂU HỎI BẮT BUỘC

### 2.1. Người dùng có bắt buộc phải chọn cây trồng không?

* **Kết luận:** **KHÔNG BẮT BUỘC.** Hệ thống cho phép người dùng gửi ảnh hoàn toàn không có thông tin loài cây.
* **Bằng chứng mã nguồn:**
  * **Tại API B2B / SaaS Endpoint (`api_server.py` L4386–L4393):**
    ```python
    # api_server.py Line 4386-4393
    async def api_v1_diagnose(
        request: Request,
        image: Optional[UploadFile] = File(None),
        file: Optional[UploadFile] = File(None),
        crop: Optional[str] = Form(None),      # <--- OPTIONAL
        mode: Optional[str] = Form(None),      # <--- OPTIONAL
        notes: Optional[str] = Form(None)
    ):
    ```
  * **Tại Endpoint chẩn đoán Web/App chính (`api_server.py` L4844–L4855):**
    ```python
    # api_server.py Line 4844-4855
    async def predict(
        request: Request,
        file: Optional[UploadFile] = File(None),
        image: Optional[UploadFile] = File(None),
        crop: Optional[str] = Form(None),           # <--- OPTIONAL
        crop_name: Optional[str] = Form(None),      # <--- OPTIONAL
        crop_id: Optional[str] = Form(None),        # <--- OPTIONAL
        crop_query: Optional[str] = Query(None),    # <--- OPTIONAL
        mode: Optional[str] = Form(None),           # <--- OPTIONAL
        mode_query: Optional[str] = Query(None),
        notes: Optional[str] = Form(None)
    ):
    ```
  * **Hệ quả vận hành:** Khi người nông dân chụp ảnh từ giao diện mobile hoặc gọi API mà không chỉ định trường `crop`, hệ thống vẫn tiếp nhận và xử lý request bình thường thay vì trả về lỗi yêu cầu chỉ định loài cây.

---

### 2.2. Nếu không chọn cây trồng, hệ thống chọn model nào để chạy?

* **Kết luận:** Hệ thống mặc định chuyển sang chế độ `"auto_standard"` và nạp trực tiếp mô hình **`Model tong`** (ViT-Base 38 lớp được huấn luyện trên tập dữ liệu PlantVillage).
* **Bằng chứng mã nguồn:**
  * **Tại `api_server.py` (L5188–L5198):**
    ```python
    # api_server.py Line 5188-5198
    target_crop = crop or crop_name or crop_id or crop_query
    raw_mode = (mode or mode_query or ("manual" if target_crop and target_crop.lower() not in ("auto", "all", "detect", "", "unknown") else "auto_standard")).strip().lower()
    if raw_mode in ("auto", "auto_standard", "standard"):
        target_mode = "auto_standard"
    ```
  * **Tại `api_server.py` (L5221–L5227):**
    ```python
    # api_server.py Line 5221-5227
    elif target_mode == "auto_standard":
        global_model_path = engine.models_dir / "Model tong"
        if not global_model_path.exists():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Mô hình AI tổng hợp (Model tong) hiện không khả dụng trên máy chủ."
            )
    ```
  * **Tại `gari_inference_engine.py` (L1682–L1687):**
    ```python
    # gari_inference_engine.py Line 1682-1687
    if norm_mode == "auto_standard":
        global_res = self.run_global_crop_identification(img)
        top_crop = global_res.get("top_crop")
    ```
  * **Tại `gari_inference_engine.py` (L1160–L1175):**
    `run_global_crop_identification()` nạp checkpoint từ thư mục `models/Model tong/` để suy luận.

---

### 2.3. Crop routing dựa trên lựa chọn người dùng, metadata hay AI?

* **Kết luận:** Hệ thống là một cơ chế lai (Hybrid) phụ thuộc vào tham số đầu vào:
  1. **Khi người dùng cung cấp `crop` (Chế độ `manual`):** Định tuyến dựa trên **Metadata/User Selection** qua hàm `resolve_priority_crop(crop)` (`gari_inference_engine.py` L1280–L1300) và `gari_crop_registry.py` (`normalize_crop_id()`).
  2. **Khi người dùng KHÔNG cung cấp `crop` (Chế độ `auto_standard`):** Định tuyến hoàn toàn dựa trên **AI Heuristic** của `Model tong` (`run_global_crop_identification()`).
* **Bằng chứng cơ chế phân loại loài của `Model tong` (`gari_inference_engine.py` L1185–L1200):**
  ```python
  # gari_inference_engine.py Line 1185-1193
  # Aggregate probabilities by crop across the 38 classes
  crop_scores: Dict[str, float] = {}
  id2label = vit_net.config.id2label
  for i in range(len(probs)):
      label = id2label[i] if isinstance(id2label, dict) and i in id2label else str(i)
      pv_prefix = label.split("___")[0] if "___" in label else label
      crop_scores[pv_prefix] = crop_scores.get(pv_prefix, 0.0) + float(probs[i])
  ```
  `Model tong` vốn là mô hình phân loại bệnh (Disease Classifier) gồm 38 lớp đóng (Closed-set 38 classes), thuộc 14 chi loài thực vật trong PlantVillage. Hệ thống đã "mượn tạm" (hack) phân bố xác suất của 38 lớp này bằng cách cộng dồn theo tiền tố tên cây (`pv_prefix`) để biến nó thành một bộ nhận diện cây trồng (Crop Identifier).

---

### 2.4. Có trường hợp nào lá cà phê, hồ tiêu, lúa, sầu riêng lọt vào Model tong không?

* **Kết luận:** **CÓ, XẢY RA TRONG CẢ HAI TÌNH HUỐNG SAU:**

#### Trường hợp 1: Người dùng không chọn cây (hoặc để `mode=auto_standard`)
* Khi người dùng upload lá Cà phê, Hồ tiêu, Lúa, hoặc Sầu riêng mà không chỉ định tham số `crop`:
  * Ảnh vượt qua `validate_leaf_gate()` vì đây là các mô thực vật thật ($ExG > 0$, tỷ lệ xanh/vàng/nâu hợp lệ).
  * Ảnh đi thẳng vào `run_global_crop_identification(img)` tại `Model tong`.
  * Vì `Model tong` là mô hình tập đóng 38 lớp của PlantVillage, nó **HOÀN TOÀN KHÔNG BIẾT** Cà phê, Hồ tiêu, Lúa, hay Sầu riêng là gì!
  * **Hệ quả thực tế (Đã kiểm chứng tại `GARI_MODEL_TONG_OOD_AUDIT.md`):**
    * Ảnh lá Cà phê thật (`field_bacterial_leaf_spot_coffee.jpg`) bị `Model tong` ép vào lớp `Potato___Early_blight` với xác suất **98.37%**!
    * Vì `Potato` có `is_priority: False` trong `PLANTVILLAGE_CROP_MAP` (`gari_inference_engine.py` L245), hệ thống trả về:  
      *"Cây trồng được nhận diện (Khoai tây) nằm ngoài phạm vi 7 loại cây ưu tiên."*
    * **RỦI RO NGHIÊM TRỌNG:** Gari sở hữu riêng mô hình ConvNeXt-Small chuyên biệt cho Cà phê (`models/Coffee`), nhưng do lá Cà phê bị `Model tong` nhận nhầm thành Khoai tây, hệ thống từ chối chẩn đoán, khiến người trồng cà phê hoàn toàn không thể tiếp cận mô hình chuyên biệt của họ!
    * Nếu một lá Cà phê, Lúa, hoặc Sầu riêng vô tình bị gán xác suất cao nhất vào `Tomato` (Cà chua) hoặc `Corn_(maize)` (Ngô), hệ thống sẽ **ĐỊNH TUYẾN SAI** sang mô hình Cà chua/Ngô, đưa ra một đơn thuốc trị bệnh Cà chua/Ngô hoàn toàn sai lệch trên cây Cà phê/Lúa/Sầu riêng!

#### Trường hợp 2: Lỗ hổng nhầm lẫn giữa Ớt cay (Chili) và Hồ tiêu (Pepper)
* Tại `gari_inference_engine.py` (L199–L207):
  ```python
  "chili": {
      "id": "chili",
      "name_vi": "Ớt",
      "name_en": "Chili",
      "has_disease_model": True,
      "disease_model_dir": "Model tong",  # <--- GÁN VÀO MODEL TONG
      "arch": "vit_base",
      "classes": ["Pepper,_bell___Bacterial_spot", "Pepper,_bell___healthy"],
      "aliases": ["chili", "chilli", "ớt", "ot", "bell pepper", "bell_pepper", "pepper_bell", "pepper,_bell", "chili pepper", "ớt cay", "ớt ngọt", "ớt chuông"]
  }
  ```
  * Nếu người dùng chọn `crop="ớt cay"` hoặc `crop="chili"`, hệ thống nạp `Model tong` và chỉ cho phép dự đoán 2 lớp: `Pepper,_bell___Bacterial_spot` và `Pepper,_bell___healthy`.
  * `Pepper,_bell` là **Ớt chuông / Ớt ngọt** (*Capsicum annuum var. grossum*), không đại diện cho các bệnh phổ biến của **Ớt cay / Ớt chỉ thiên** Việt Nam (bệnh thán thư *Colletotrichum*, bệnh héo xanh vi khuẩn *Ralstonia*, virus khảm lá).
  * Hơn nữa, từ khóa tiếng Anh `"pepper"` trong dân gian vừa chỉ Hồ tiêu (*Black Pepper - Piper nigrum*), vừa chỉ Ớt. Trong alias của `pepper` (`gari_inference_engine.py` L178), từ khóa `"pepper"` trỏ về `Black_Pepper`, nhưng nếu người dùng nhầm lẫn gõ `"ớt"`, ảnh hồ tiêu có thể bị ép vào `Model tong`.

---

### 2.5. Có code path nào bypass Leaf Gate không?

* **Kết luận:** **KHÔNG CÓ CODE PATH NÀO BYPASS ĐƯỢC LEAF GATE TRONG `engine.predict()`.**
* **Bằng chứng mã nguồn (`gari_inference_engine.py` L1632–L1671):**
  * Trong hàm `predict()`, `validate_leaf_gate(img)` được đặt ở ngay Bước 1 (Part 1). Nếu `validation_status != "LEAF_VALID"`, hệ thống `return` ngay lập tức, ngắt toàn bộ pipeline suy luận, Grad-CAM, và trừ quota.
  * Cả `api_v1_diagnose` (L4478) và `predict` (L5250) đều nhận kết quả kiểm tra `val_status` từ engine và trả về `HTTP 422` nếu vi phạm.
* **ĐIỂM YẾU CHÍ MẠNG CỦA LEAF GATE:**
  * Leaf Gate hiện tại chỉ là **Bộ lọc mô thực vật** (Botanical Leaf Tissue Filter): nó dùng Excess Green Index ($ExG = 2G - R - B$), tỷ lệ màu xanh/vàng/nâu, và độ sắc nét Laplacian để phân biệt lá cây với khuôn mặt, xe cộ, chó mèo (`5_non_leaf.jpg`).
  * **LEAF GATE HOÀN TOÀN KHÔNG BIẾT ĐÂY LÀ LÁ GÌ!**
  * Một chiếc lá Cà phê thật, lá Hồ tiêu thật, lá Sầu riêng thật, lá Lúa thật, lá Trầu không, hoặc lá Cỏ dại bên đường **HOÀN TOÀN VƯỢT QUA LEAF GATE 100%**.
  * Sau khi vượt qua Leaf Gate, việc thiếu một **Crop Scope Gate** khiến chiếc lá lạ này bị đẩy thẳng vào cỗ máy 38 lớp của `Model tong`.

---

## 3. NGUY CƠ BẪY XÁC THỰC VÒNG TRÒN (CIRCULAR VALIDATION TRAP)

Hệ thống hiện tại mắc phải lỗi kiến trúc kinh điển của hệ thống Closed-Set AI:

```mermaid
flowchart TD
    A["Ảnh đầu vào (Lá Cà phê OOD)"] --> B["Leaf Gate: Kiểm tra màu xanh & cạnh"]
    B -->|"PASS (Mô thực vật thật)"| C["Model tong (ViT 38 lớp PlantVillage)"]
    C -->|"Ép Softmax vào 38 lớp"| D["Lớp dự đoán: Potato___Early_blight (98.37%)"]
    D --> E["Tổng hợp Crop Score: Khoai tây = 0.9837 > 0.35"]
    E --> F["Kiểm tra PLANTVILLAGE_CROP_MAP: Khoai tây is_priority = False"]
    F --> G["KẾT LUẬN SAI: 'Ảnh khoai tây ngoài phạm vi ưu tiên'"]
    
    style A fill:#fef3c7,stroke:#d97706,stroke-width:2px
    style C fill:#fee2e2,stroke:#dc2626,stroke-width:2px
    style G fill:#fecaca,stroke:#b91c1c,stroke-width:2px
```

* **Bản chất kỹ thuật:** Hàm Softmax chuẩn hóa vector logits theo công thức $\sum \sigma(z)_i = 1$. Khi đưa một phân bố ảnh OOD (chưa từng thấy trong quá trình huấn luyện) vào mạng neuron, mạng buộc phải phân bổ 100% xác suất vào 38 lớp có sẵn.
* Logit của lớp giống nhất về mặt hình thái học (ở đây là lá Khoai tây bị đốm nâu) sẽ chiếm ưu thế áp đảo.
* Điểm số 98.37% không phản ánh sự thật rằng ảnh là Khoai tây, mà chỉ phản ánh rằng **trong số 38 lớp, ảnh này giống Khoai tây nhất**.
* Việc lấy kết quả dự đoán của chính `Model tong` để làm căn cứ xác định loài cây, rồi lại dùng kết quả đó để quyết định có cho phép chẩn đoán hay từ chối, chính là **Bẫy xác thực vòng tròn (Circular Validation Trap)**.

---

## 4. TỔNG KẾT MA TRẬN LỖ HỔNG HIỆN TẠI

| Thành phần | Cơ chế hiện tại | Rủi ro phát hiện | Mức độ nghiêm trọng |
| :--- | :--- | :--- | :--- |
| **Yêu cầu chọn cây** | Không bắt buộc (`crop=None`) | Người dùng upload tự do, hệ thống rơi vào chế độ đoán mò | **CRITICAL** |
| **Chế độ mặc định** | `auto_standard` (`Model tong`) | Ép ảnh vào tập đóng 38 lớp của PlantVillage | **CRITICAL** |
| **Nhận diện loài** | Cộng dồn Softmax của `Model tong` | Circular validation; Cà phê bị biến thành Khoai tây | **CRITICAL** |
| **Bảo vệ Cà phê / Hồ tiêu / Lúa** | Chỉ khả dụng nếu người dùng chọn tay | Bị chặn hoặc chẩn đoán sai nếu người dùng không chọn | **HIGH** |
| **Sầu riêng (Durian)** | Chưa có disease model | Không có Crop Scope Gate để từ chối an toàn ngay từ đầu | **MEDIUM** |
| **Ớt (Chili) vs Hồ tiêu (Pepper)** | Gộp Ớt cay vào Ớt chuông `Model tong` | Sai lệch bệnh học trầm trọng giữa nông nghiệp Việt Nam và PlantVillage | **HIGH** |
| **Leaf Gate** | Lọc theo màu sắc $ExG$ và Laplacian | Chỉ lọc được non-leaf, không lọc được OOD leaf | **HIGH** |
