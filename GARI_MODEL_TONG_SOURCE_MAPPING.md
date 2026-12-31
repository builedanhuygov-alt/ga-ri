# GARI — BÁO CÁO ÁNH XẠ SOURCE VÀ ĐẶC TẢ KỸ THUẬT MODEL TỔNG
**Model mục tiêu:** `Model tong`  
**Dự án:** Gari — AI Plant Disease Diagnosis  
**Workspace:** `D:\leaf-diseases-detector-main`  
**Thời điểm thẩm định:** 2026-11-21  
**Mục đích:** Đặc tả nguồn gốc, kiến trúc, tham số, preprocessing và pipeline suy luận của `Model tong` phục vụ triển khai môi trường Google Colab Free (Inference-Only).

---

## 1. TỔNG QUAN XÁC ĐỊNH MÔ HÌNH (MODEL IDENTIFICATION) `[VERIFIED]`

Qua quá trình rà soát toàn bộ thư mục `models/` và codebase Python (`gari_inference_engine.py`, `gari_capability_registry.py`, `api_server.py`), thông tin nhận dạng chính xác của mô hình như sau:

| Thuộc tính | Chi tiết xác minh từ Source |
| :--- | :--- |
| **Thư mục mô hình** | `D:\leaf-diseases-detector-main\models\Model tong` |
| **Tên định danh trong Engine** | `"Model tong"` |
| **Tên hiển thị người dùng** | `"Model tong (ViT-Base PlantVillage)"` |
| **File Checkpoint chính** | `models/Model tong/model.safetensors` |
| **Dung lượng Checkpoint** | `343,334,720 bytes` (~327.43 MB) |
| **Mã băm SHA-256 Checkpoint** | `bd8a34297aeb14dbc558e02474d8a4648cbb605cd6d3e9c61c49db5ed37c89f0` |
| **File cấu hình kiến trúc** | `models/Model tong/config.json` (3,506 bytes) |
| **File cấu hình Preprocessor** | `models/Model tong/preprocessor_config.json` (605 bytes) |
| **Báo cáo đánh giá lớp** | `models/Model tong/per_class_report.csv` (2,492 bytes) |
| **Tài liệu nguồn (README)** | `models/Model tong/README.md` (4,098 bytes) |

---

## 2. NGUỒN GỐC HUẤN LUYỆN & KIẾN TRÚC MÔ HÌNH (ARCHITECTURE SPECIFICATION) `[VERIFIED]`

### 2.1. Nguồn gốc huẩn luyện (Provenance)
- **Base Model:** `google/vit-base-patch16-224-in21k` (Hugging Face Vision Transformer).
- **Fine-tuning Dataset:** PlantVillage (38 crop-disease classes trên 14 loài cây trồng nông nghiệp).
- **Hugging Face Hub Origin:** `kimcomehome/plantvillage-vit-leaf-disease`.
- **Bản quyền gốc:** CC-BY-SA 3.0.
- **Mục đích ban đầu:** Xây dựng module sàng lọc bệnh cây trồng cho nông hộ nhỏ. Trong Gari, mô hình đảm nhận 2 vai trò: Nhận diện loài cây toàn cục (Global Crop Identification) và Chẩn đoán bệnh trên cây Ớt ngọt (Chili / Bell Pepper).

### 2.2. Kiến trúc chi tiết (Network Architecture)
- **Framework:** `transformers` (`AutoModelForImageClassification`).
- **Lớp kiến trúc (Model Class):** `transformers.models.vit.modeling_vit.ViTForImageClassification`.
- **Tổng số tham số (Parameter Count):** **85,827,878 tham số** (~85.8M params).
- **Kích thước hidden (Hidden Size):** 768.
- **Số lớp Transformer Encoder (Hidden Layers):** 12.
- **Số Attention Heads:** 12.
- **Kích thước Intermediate (MLP):** 3,072.
- **Hàm kích hoạt (Activation):** GELU (`gelu`).
- **Kích thước Patch:** $16 \times 16$ pixels (`patch_size: 16`).
- **Số lượng nhãn phân loại (Output Classes):** 38 nhãn (`num_labels: 38`).
- **Kiểu dữ liệu trọng số:** Float32 (`dtype: float32`).

---

## 3. TIỀN XỬ LÝ ẢNH (IMAGE PREPROCESSING PIPELINE) `[VERIFIED]`

Được định nghĩa tại `ModelEntry.preprocess()` trong `gari_inference_engine.py` (dòng 630-644) và `run_global_crop_identification()` (dòng 1148-1155):

```
Ảnh gốc (PIL.Image)
       │
       ▼
1. Sửa góc xoay EXIF: ImageOps.exif_transpose(img).convert("RGB")
       │
       ▼
2. Resize Bilinear: img.resize((224, 224), Image.BILINEAR)
       │
       ▼
3. Chia thang điểm pixel [0, 255] -> [0.0, 1.0]: np.asarray(..., np.float32) / 255.0
       │
       ▼
4. Trừ Mean & chia Std: (pixel - [0.5, 0.5, 0.5]) / [0.5, 0.5, 0.5]
       │  (Tương đương: pixel * 2.0 - 1.0 -> dải giá trị [-1.0, 1.0])
       ▼
5. Chuyển kênh màu HWC -> CHW: x.transpose(2, 0, 1)
       │
       ▼
6. Thêm chiều Batch & chuyển PyTorch Tensor: torch.from_numpy(...).float().unsqueeze(0)
       │
       ▼
Tensor đầu vào: Shape (1, 3, 224, 224), dtype=torch.float32
```

> [!IMPORTANT]
> `Model tong` sử dụng chuẩn ViT (`mean=[0.5, 0.5, 0.5]`, `std=[0.5, 0.5, 0.5]`), **KHÁC HOÀN TOÀN** chuẩn ImageNet tiêu chuẩn (`mean=[0.485, 0.456, 0.406]`, `std=[0.229, 0.224, 0.225]`) vốn được dùng cho các mô hình CNN (ConvNeXt, ResNet). Nếu áp dụng sai mean/std, kết quả dự đoán sẽ bị sai lệch nghiêm trọng.

---

## 4. BẢNG MÃ HÓA 38 LỚP & DỊCH NGHĨA TIẾNG VIỆT (CLASS MAPPING) `[VERIFIED]`

Trích xuất từ `models/Model tong/config.json` và hệ thống bản địa hóa `localization/disease_vi.json`:

| Index | Tên lớp gốc (PlantVillage Label) | Cây trồng | Tên bệnh tiếng Việt (Gari Localization) |
| :---: | :--- | :--- | :--- |
| **0** | `Apple___Apple_scab` | Táo tây | Bệnh vảy táo (Apple scab) |
| **1** | `Apple___Black_rot` | Táo tây | Bệnh thối đen trên táo |
| **2** | `Apple___Cedar_apple_rust` | Táo tây | Bệnh rỉ sắt táo tuyết tùng |
| **3** | `Apple___healthy` | Táo tây | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh |
| **4** | `Blueberry___healthy` | Việt quất | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh |
| **5** | `Cherry_(including_sour)___Powdery_mildew` | Anh đào | Bệnh phấn trắng trên anh đào |
| **6** | `Cherry_(including_sour)___healthy` | Anh đào | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh |
| **7** | `Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot` | Ngô | Bệnh đốm xám lá ngô (Cercospora) |
| **8** | `Corn_(maize)___Common_rust_` | Ngô | Bệnh gỉ sắt thông thường trên ngô |
| **9** | `Corn_(maize)___Northern_Leaf_Blight` | Ngô | Bệnh cháy lá ngô phương Bắc |
| **10** | `Corn_(maize)___healthy` | Ngô | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh |
| **11** | `Grape___Black_rot` | Nho | Bệnh thối đen quả nho |
| **12** | `Grape___Esca_(Black_Measles)` | Nho | Bệnh Esca (Black Measles) trên nho |
| **13** | `Grape___Leaf_blight_(Isariopsis_Leaf_Spot)` | Nho | Bệnh đốm lá Isariopsis trên nho |
| **14** | `Grape___healthy` | Nho | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh |
| **15** | `Orange___Haunglongbing_(Citrus_greening)` | Cam | Bệnh vàng lá gân xanh (Huanglongbing) |
| **16** | `Peach___Bacterial_spot` | Đào | Bệnh đốm vi khuẩn trên đào |
| **17** | `Peach___healthy` | Đào | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh |
| **18** | `Pepper,_bell___Bacterial_spot` | Ớt ngọt | Bệnh đốm vi khuẩn trên ớt ngọt |
| **19** | `Pepper,_bell___healthy` | Ớt ngọt | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh |
| **20** | `Potato___Early_blight` | Khoai tây | Bệnh đốm vòng / sương mai sớm khoai tây |
| **21** | `Potato___Late_blight` | Khoai tây | Bệnh mốc sương / sương mai muộn khoai tây |
| **22** | `Potato___healthy` | Khoai tây | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh |
| **23** | `Raspberry___healthy` | Mâm xôi | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh |
| **24** | `Soybean___healthy` | Đậu nành | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh |
| **25** | `Squash___Powdery_mildew` | Bí đỏ | Bệnh phấn trắng trên bí đỏ |
| **26** | `Strawberry___Leaf_scorch` | Dâu tây | Bệnh cháy mép lá dâu tây |
| **27** | `Strawberry___healthy` | Dâu tây | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh |
| **28** | `Tomato___Bacterial_spot` | Cà chua | Bệnh đốm vi khuẩn trên cà chua |
| **29** | `Tomato___Early_blight` | Cà chua | Bệnh đốm vòng / sương mai sớm cà chua |
| **30** | `Tomato___Late_blight` | Cà chua | Bệnh mốc sương / sương mai muộn cà chua |
| **31** | `Tomato___Leaf_Mold` | Cà chua | Bệnh đốm mốc lá cà chua |
| **32** | `Tomato___Septoria_leaf_spot` | Cà chua | Bệnh đốm lá Septoria trên cà chua |
| **33** | `Tomato___Spider_mites Two-spotted_spider_mite` | Cà chua | Nhện đỏ hai chấm hại lá cà chua |
| **34** | `Tomato___Target_Spot` | Cà chua | Bệnh đốm lá mục tiêu (Target Spot) |
| **35** | `Tomato___Tomato_Yellow_Leaf_Curl_Virus` | Cà chua | Bệnh virus xoăn vàng lá cà chua (TYLCV) |
| **36** | `Tomato___Tomato_mosaic_virus` | Cà chua | Bệnh virus khảm lá cà chua (ToMV) |
| **37** | `Tomato___healthy` | Cà chua | Lá khỏe mạnh, không phát hiện dấu hiệu bệnh |

---

## 5. LUỒNG SUY LUẬN VÀ TÍNH ĐỘ TIN CẬY (INFERENCE & CONFIDENCE FLOW) `[VERIFIED]`

### 5.1. Nạp và khởi tạo mô hình
```python
from transformers import AutoModelForImageClassification
import torch

net = AutoModelForImageClassification.from_pretrained(
    "models/Model tong",
    local_files_only=True
)
net.eval()
for p in net.parameters():
    p.requires_grad = False
```

### 5.2. Tính toán phân phối xác suất
```python
with torch.inference_mode():
    outputs = net(tensor)
    logits = outputs.logits
    probs = torch.softmax(logits, dim=1)[0].cpu().numpy()
```

### 5.3. Gom cụm xác suất cây trồng (Crop Probability Aggregation)
Hệ thống tổng hợp xác suất biên (marginal probability) của 14 loài cây bằng cách cộng dồn các lớp bệnh của từng loài:
$$P(\text{Crop}_k) = \sum_{i \in \text{Classes}(\text{Crop}_k)} P(\text{Class}_i)$$

### 5.4. Đánh giá độ tin cậy và cảnh báo bất định (Uncertainty Gates)
- **Ngưỡng không chắc chắn (Uncertain):** Nếu $P(\text{Top\_Crop}) < 0.35$ hoặc độ chênh lệch $(P(\text{Top 1}) - P(\text{Top 2})) < 0.08$ khi $P(\text{Top 1}) < 0.50$, hệ thống gắn cờ `is_uncertain = True`.
- **Phân loại độ tin cậy:**
  - Cao (High): $\ge 0.70$
  - Trung bình (Medium): $0.45 \le \text{Score} < 0.70$
  - Thấp (Low): $< 0.45$

---

## 6. KẾT QUẢ THỰC NGHIỆM ĐỐI CHIẾU LOCAL TRÊN MÁY WINDOWS `[VERIFIED]`

Đã chạy kiểm thử trực tiếp trên Python 3.12 (`.venv/Scripts/python.exe`) tại máy local:

| Mẫu thử | File ảnh thực tế | Kết quả dự đoán Top 1 | Xác suất (Softmax) | Đánh giá |
| :--- | :--- | :--- | :--- | :--- |
| **1. Ảnh test tổng quát** | `tests/fixtures/test_leaf.jpg` | `Corn_(maize)___healthy` | **10.71%** | Bất định (Uncertain), đúng thiết kế khi ảnh lá không rõ ràng. |
| **2. Ảnh lá Ớt khỏe mạnh** | `data/.../Pepper__bell___healthy/00100ffa...` | `Pepper,_bell___healthy` | **98.75%** | **Khớp 100% nhãn gốc**, độ tự tin cao. |

---

## 7. DEPENDENCY REQUIREMENTS CHO MÔI TRƯỜNG COLAB `[VERIFIED]`

Để chạy mô hình `Model tong` độc lập trên Google Colab Free, chỉ cần cài đặt các thư viện:
- `torch >= 2.0.0` (Colab có sẵn)
- `torchvision >= 0.15.0` (Colab có sẵn)
- `transformers >= 4.30.0`
- `safetensors >= 0.3.0`
- `Pillow >= 9.0.0` (Colab có sẵn)
- `numpy >= 1.22.0` (Colab có sẵn)
- `matplotlib` (Colab có sẵn, dùng trực quan hóa kết quả)
- `psutil` (Colab có sẵn, dùng đo RAM CPU)

> [!NOTE]
> Không cần cài đặt FastAPI, Uvicorn, SQLite, Cloudflare, Litestream hay Vercel SDK trong môi trường Colab này, đảm bảo tài nguyên chỉ dùng cho suy luận và benchmark.
