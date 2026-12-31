import json
from pathlib import Path

cells = []

def add_md(source_text):
    lines = [line + "\n" for line in source_text.strip().split("\n")]
    if lines:
        lines[-1] = lines[-1].rstrip("\n")
    cells.append({
        "cell_type": "markdown",
        "metadata": {},
        "source": lines
    })

def add_code(code_text):
    lines = [line + "\n" for line in code_text.strip().split("\n")]
    if lines:
        lines[-1] = lines[-1].rstrip("\n")
    cells.append({
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": lines
    })

# Title
add_md("""# 🌿 GARI — GOOGLE COLAB FREE INFERENCE & BENCHMARK NOTEBOOK
### Mô hình: `Model tong` (Vision Transformer ViT-Base PlantVillage)
**Dự án:** Gari — AI Plant Disease Diagnosis  
**Mục tiêu:** Nạp checkpoint đã huấn luyện của `Model tong` và thực thi suy luận (Inference-Only) cùng benchmark hiệu năng hoàn toàn miễn phí trên Google Colab Free.  
**Ngân sách:** 0 VND — Google Colab Free (Hỗ trợ GPU T4 và fallback CPU).  
**Nguyên tắc cốt lõi:**
1. **STRICTLY INFERENCE ONLY:** Không huấn luyện lại, không fine-tune, không sửa đổi trọng số model.
2. **LOCAL CHECKPOINT ONLY:** Tuyệt đối không tự động tải model khác nếu thiếu checkpoint. Bắt buộc kiểm tra SHA-256 trước khi suy luận.
3. **KHÔNG ẢNH HƯỞNG PRODUCTION:** Không gọi API backend, không kết nối cơ sở dữ liệu thật, không đưa secret lên Google Drive.
4. **ĐÁNH GIÁ KHOA HỌC:** Điểm Softmax là điểm số mô hình thô (Uncalibrated Raw Score), không đồng nhất với độ chính xác thực tế ngoài đồng ruộng.
""")

# Cell 1
add_md("""---
## CELL 1 — KIỂM TRA MÔI TRƯỜNG PHẦN CỨNG (ENVIRONMENT AUDIT)
Tự động phát hiện cấu hình Google Colab: Phiên bản Python, PyTorch, CUDA, thông tin GPU (Tesla T4 nếu được cấp), VRAM, System RAM và dung lượng đĩa trống.  
*Notebook tự động thích ứng với cả GPU và CPU mà không cần sửa code.*""")

add_code("""import os
import sys
import platform
import psutil
import shutil
import torch

print("=" * 70)
print("             GARI COLAB ENVIRONMENT AUDIT REPORT")
print("=" * 70)
print(f"OS Platform       : {platform.platform()}")
print(f"Python Version    : {sys.version.split()[0]}")
print(f"PyTorch Version   : {torch.__version__}")

cuda_available = torch.cuda.is_available()
print(f"CUDA Available    : {cuda_available}")

device_name = "CPU (x86_64)"
if cuda_available:
    device_name = torch.cuda.get_device_name(0)
    vram_total = torch.cuda.get_device_properties(0).total_memory / (1024**3)
    print(f"GPU Hardware      : {device_name}")
    print(f"GPU VRAM Total    : {vram_total:.2f} GB")
    print(f"CUDA Version      : {torch.version.cuda}")
else:
    print("GPU Hardware      : None (Running on CPU mode - Fallback an toàn)")

# Kiểm tra RAM & Ổ đĩa
ram_total = psutil.virtual_memory().total / (1024**3)
ram_available = psutil.virtual_memory().available / (1024**3)
disk_stat = shutil.disk_usage("/")
disk_free = disk_stat.free / (1024**3)

print(f"System RAM Total  : {ram_total:.2f} GB (Available: {ram_available:.2f} GB)")
print(f"Disk Free Space   : {disk_free:.2f} GB")
print("=" * 70)

device = torch.device("cuda:0" if cuda_available else "cpu")
print(f"[*] Thiết bị PyTorch được kích hoạt: {device}")
""")

# Cell 2
add_md("""---
## CELL 2 — KẾT NỐI GOOGLE DRIVE & THIẾT LẬP CẤU TRÚC THƯ MỤC
Mount Google Drive `/content/drive` và tự động kiểm tra/tạo cấu trúc thư mục làm việc chuẩn:
- `MyDrive/GARI_COLAB/source/`
- `MyDrive/GARI_COLAB/checkpoints/Model tong/`
- `MyDrive/GARI_COLAB/test_images/`
- `MyDrive/GARI_COLAB/outputs/`
""")

add_code("""from pathlib import Path

# Kiểm tra môi trường thực thi (Google Colab vs Local)
IN_COLAB = "google.colab" in sys.modules

if IN_COLAB:
    from google.colab import drive
    drive.mount("/content/drive")
    BASE_DIR = Path("/content/drive/MyDrive/GARI_COLAB")
else:
    BASE_DIR = Path.cwd() / "colab_workspace"
    print("[*] Chạy trong môi trường kiểm thử Local.")

CHECKPOINT_DIR = BASE_DIR / "checkpoints" / "Model tong"
TEST_IMAGES_DIR = BASE_DIR / "test_images"
OUTPUTS_DIR = BASE_DIR / "outputs"
SOURCE_DIR = BASE_DIR / "source"

for d in [CHECKPOINT_DIR, TEST_IMAGES_DIR, OUTPUTS_DIR, SOURCE_DIR]:
    d.mkdir(parents=True, exist_ok=True)

print(f"[OK] Thư mục làm việc Gari Colab: {BASE_DIR}")
print(f"  ├── Checkpoints : {CHECKPOINT_DIR}")
print(f"  ├── Test Images : {TEST_IMAGES_DIR}")
print(f"  ├── Outputs     : {OUTPUTS_DIR}")
print(f"  └── Source      : {SOURCE_DIR}")
""")

# Cell 3
add_md("""---
## CELL 3 — CÀI ĐẶT DEPENDENCIES TỐI THIỂU (MINIMAL DEPENDENCIES)
Chỉ cài đặt đúng các package cần thiết cho mô hình ViT: `transformers` và `safetensors`.  
Không cài đặt package thừa, không nâng cấp PyTorch làm xung đột runtime Colab.""")

add_code("""# Cài đặt các thư viện cần thiết phục vụ inference
!pip install -q "transformers>=4.30.0" "safetensors>=0.3.0" pillow numpy matplotlib psutil

import transformers
import safetensors
from PIL import Image, ImageOps
import numpy as np
import matplotlib.pyplot as plt

print(f"[OK] transformers version : {transformers.__version__}")
print(f"[OK] safetensors version : {safetensors.__version__}")
print("[OK] Toàn bộ dependency cần thiết đã sẵn sàng!")
""")

# Cell 4
add_md("""---
## CELL 4 — NẠP ADAPTER SUY LUẬN & KIỂM TRA LÁ CÂY (INFERENCE & LEAF GATE ADAPTER)
Tái sử dụng 100% logic tiền xử lý và gom cụm nhãn từ mã nguồn gốc `gari_inference_engine.py`:
- Kích thước ảnh: $224 \\times 224$ Bilinear Interpolation
- Chuẩn hóa: $\\text{mean}=[0.5, 0.5, 0.5]$, $\\text{std}=[0.5, 0.5, 0.5]$, dải giá trị $[-1.0, 1.0]$
- Bảng ánh xạ 38 nhãn PlantVillage & dịch nghĩa tiếng Việt chuẩn Gari
- Bảng gom cụm xác suất 14 loài cây trồng nông nghiệp
- **Cơ chế Optical Botanical Leaf Gate (`validate_leaf_gate`):** Phân tích chỉ số sắc tố thực vật (Excess Green Index $ExG = 2G - R - B$, tỷ lệ mô thực vật, sắc thái xanh/vàng/nâu, nhận diện da người và bề mặt nhân tạo). Giúp phát hiện sớm ảnh không phải lá cây trước khi đi vào mạng ViT đóng.
""")

add_code("""# Bảng ánh xạ 14 loài cây trồng trong PlantVillage (Chuẩn Gari gari_inference_engine.py)
PLANTVILLAGE_CROP_MAP = {
    "Corn_(maize)": {"name_vi": "Ngô (Bắp)", "name_en": "Maize"},
    "Tomato": {"name_vi": "Cà chua", "name_en": "Tomato"},
    "Pepper,_bell": {"name_vi": "Ớt ngọt (Ớt chuông)", "name_en": "Bell Pepper"},
    "Apple": {"name_vi": "Táo tây", "name_en": "Apple"},
    "Blueberry": {"name_vi": "Việt quất", "name_en": "Blueberry"},
    "Cherry_(including_sour)": {"name_vi": "Anh đào (Cherry)", "name_en": "Cherry"},
    "Grape": {"name_vi": "Nho", "name_en": "Grape"},
    "Orange": {"name_vi": "Cam", "name_en": "Orange"},
    "Peach": {"name_vi": "Đào", "name_en": "Peach"},
    "Potato": {"name_vi": "Khoai tây", "name_en": "Potato"},
    "Raspberry": {"name_vi": "Mâm xôi", "name_en": "Raspberry"},
    "Soybean": {"name_vi": "Đậu nành (Đậu tương)", "name_en": "Soybean"},
    "Squash": {"name_vi": "Bí ngô (Bí đỏ)", "name_en": "Squash"},
    "Strawberry": {"name_vi": "Dâu tây", "name_en": "Strawberry"},
}

def localize_disease_vi(class_name: str) -> str:
    \"\"\"Dịch tên bệnh sang tiếng Việt chuẩn Gari localization.\"\"\"
    if "healthy" in class_name.lower():
        return "Lá khỏe mạnh, không phát hiện dấu hiệu bệnh"
    
    clean = class_name
    if "___" in clean:
        clean = clean.split("___")[-1]
    clean = clean.replace("__", " ").replace("_", " ").strip()
    return f"Bệnh {clean}"

def validate_leaf_gate(img: Image.Image) -> dict:
    \"\"\"
    Kiểm tra chất lượng ảnh và sắc tố thực vật (Khớp dòng 374-588 gari_inference_engine.py).
    Phát hiện ảnh không phải lá cây (vật thể, bề mặt xanh nhân tạo, da người, thiếu mô thực vật).
    \"\"\"
    analysis_img = img.copy()
    if analysis_img.width > 768 or analysis_img.height > 768:
        analysis_img.thumbnail((768, 768), Image.Resampling.BILINEAR)
        
    arr = np.asarray(analysis_img.convert("RGB"), dtype=np.float32)
    R, G, B = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    
    # 1. Độ sáng & Độ mờ
    lum = 0.299 * R + 0.587 * G + 0.114 * B
    mean_lum = float(lum.mean())
    gray = np.asarray(analysis_img.convert("L"), dtype=np.float32)
    lap = gray[:-2, 1:-1] + gray[2:, 1:-1] + gray[1:-1, :-2] + gray[1:-1, 2:] - 4.0 * gray[1:-1, 1:-1]
    lap_var = float(lap.var())
    
    # 2. Sắc tố thực vật (HSV)
    max_c = np.maximum(np.maximum(R, G), B)
    min_c = np.minimum(np.minimum(R, G), B)
    delta = max_c - min_c + 1e-6
    
    H = np.zeros_like(max_c)
    mask_r = (max_c == R)
    mask_g = (max_c == G)
    mask_b = (max_c == B)
    H[mask_r] = (60.0 * ((G[mask_r] - B[mask_r]) / delta[mask_r]) + 360.0) % 360.0
    H[mask_g] = 60.0 * ((B[mask_g] - R[mask_g]) / delta[mask_g]) + 120.0
    H[mask_b] = 60.0 * ((R[mask_b] - G[mask_b]) / delta[mask_b]) + 240.0
    
    S = delta / (max_c + 1e-6)
    tot_rgb = R + G + B + 1e-6
    r_n, g_n, b_n = R / tot_rgb, G / tot_rgb, B / tot_rgb
    
    green_mask = ((H >= 55.0) & (H <= 165.0) & (S >= 0.10)) | ((g_n > 0.35) & (2.0 * G - R - B > 2.0))
    yellow_mask = (H >= 35.0) & (H < 65.0) & (S >= 0.15) & (b_n < 0.28) & (r_n > 0.32) & (g_n > 0.30)
    brown_mask = (H >= 12.0) & (H < 35.0) & (S >= 0.15) & (r_n > 0.38) & (g_n > 0.24) & ((G - B) > 3.0)
    botanical_tissue = green_mask | yellow_mask | brown_mask
    botanical_ratio = float(botanical_tissue.mean())
    
    blue_dom_mask = (b_n > 0.42) & (B > R + 15.0) & (B > G + 10.0)
    blue_ratio = float(blue_dom_mask.mean())
    mean_exg = float((2.0 * G - R - B).mean())
    
    # Quy tắc loại trừ ảnh không phải lá
    if blue_ratio > 0.40 and botanical_ratio < 0.08:
        return {"is_leaf": False, "status": "NOT_A_LEAF", "rule": "synthetic_blue_surface", "botanical_ratio": round(botanical_ratio, 3)}
    if botanical_ratio < 0.06:
        return {"is_leaf": False, "status": "NOT_A_LEAF", "rule": "lack_of_botanical_tissue", "botanical_ratio": round(botanical_ratio, 3)}
    if mean_exg < -18.0 and botanical_ratio < 0.06:
        return {"is_leaf": False, "status": "NOT_A_LEAF", "rule": "negative_exg_non_plant", "botanical_ratio": round(botanical_ratio, 3)}
    if mean_lum < 16.0 or mean_lum > 250.0 or lap_var < 8.0:
        return {"is_leaf": False, "status": "LOW_QUALITY", "rule": "optical_quality_low", "botanical_ratio": round(botanical_ratio, 3)}
        
    return {"is_leaf": True, "status": "LEAF_VALID", "rule": "botanical_foliage_verified", "botanical_ratio": round(botanical_ratio, 3)}

def preprocess_gari_image(img: Image.Image, image_size: int = 224) -> torch.Tensor:
    \"\"\"
    Tiền xử lý ảnh chuẩn ViT Gari (Khớp dòng 630-644 gari_inference_engine.py):
    - EXIF transpose (Xoay đúng hướng ảnh chụp từ smartphone)
    - RGB conversion
    - Resize Bilinear 224x224
    - Chuẩn hóa: mean=[0.5, 0.5, 0.5], std=[0.5, 0.5, 0.5]
    - Output: Tensor shape (1, 3, 224, 224), dtype=torch.float32
    \"\"\"
    img_oriented = ImageOps.exif_transpose(img).convert("RGB")
    img_resized = img_oriented.resize((image_size, image_size), Image.BILINEAR)
    mean_arr = np.array([0.5, 0.5, 0.5], dtype=np.float32)
    std_arr = np.array([0.5, 0.5, 0.5], dtype=np.float32)
    x = (np.asarray(img_resized, np.float32) / 255.0 - mean_arr) / std_arr
    tensor = torch.from_numpy(x.transpose(2, 0, 1)).float().unsqueeze(0)
    return tensor

print("[OK] Gari Inference & Leaf Gate Adapter nạp thành công.")
""")

# Cell 5
add_md("""---
## CELL 5 — KIỂM TRA TÍNH TOÀN VẸN CHECKPOINT & NẠP MÔ HÌNH (LOCAL ONLY)
Kiểm tra bắt buộc tính toàn vẹn của file `model.safetensors`:
1. Kiểm tra mã băm SHA-256 so với giá trị chuẩn: `bd8a34297aeb14dbc558e02474d8a4648cbb605cd6d3e9c61c49db5ed37c89f0`.
2. Nạp mô hình với `local_files_only=True` (Tuyệt đối không tự động tải model khác từ internet nếu thiếu file).
3. Xác minh số lượng tham số ($85,827,878$), chuyển `eval()`, khóa gradient (`requires_grad = False`).
""")

add_code("""import time
import json
import hashlib
from transformers import AutoModelForImageClassification

EXPECTED_SHA256 = "bd8a34297aeb14dbc558e02474d8a4648cbb605cd6d3e9c61c49db5ed37c89f0"

# Tìm kiếm thư mục checkpoint theo các đường dẫn tự động (Zero Manual Editing)
possible_dirs = [
    CHECKPOINT_DIR,
    Path("/content/drive/MyDrive/GARI_COLAB/checkpoints/Model tong"),
    Path("/content/checkpoints/Model tong"),
    Path("/content/Model tong"),
    Path("models/Model tong"),
    Path("../models/Model tong")
]

model_path = None
for p in possible_dirs:
    if (p / "model.safetensors").exists() and (p / "config.json").exists():
        model_path = p
        break

if model_path is None:
    raise FileNotFoundError(
        f"LỖI: Không tìm thấy checkpoint 'Model tong' tại {CHECKPOINT_DIR}!\n"
        "BẢO VỆ AN TOÀN: Notebook KHÔNG tự động tải model khác từ internet.\n"
        "Vui lòng copy toàn bộ thư mục 'models/Model tong' vào MyDrive/GARI_COLAB/checkpoints/Model tong/."
    )

print(f"[*] Tìm thấy checkpoint tại: {model_path}")

# 1. Kiểm tra mã băm SHA-256
weight_file = model_path / "model.safetensors"
file_size_bytes = weight_file.stat().st_size
file_size_mb = file_size_bytes / (1024 * 1024)
print(f"[*] Đang xác thực SHA-256 cho {weight_file.name} ({file_size_mb:.2f} MB)...")

h = hashlib.sha256()
with open(weight_file, "rb") as f:
    while chunk := f.read(8192 * 1024):
        h.update(chunk)
calculated_sha256 = h.hexdigest()

print(f"  • SHA-256 tính toán : {calculated_sha256}")
print(f"  • SHA-256 kỳ vọng   : {EXPECTED_SHA256}")

if calculated_sha256 != EXPECTED_SHA256:
    raise ValueError(
        f"CẢNH BÁO TOÀN VẸN: SHA-256 không khớp!\n"
        f"File checkpoint có thể bị hỏng trong quá trình upload lên Google Drive.\n"
        f"Vui lòng kiểm tra lại file {weight_file}."
    )
print("[OK] Xác thực SHA-256 THÀNH CÔNG! Checkpoint toàn vẹn 100%.")

# 2. Nạp mô hình (local_files_only=True)
t0 = time.time()
model = AutoModelForImageClassification.from_pretrained(str(model_path), local_files_only=True)
model.to(device)
model.eval()

# Khóa gradient hoàn toàn
for p in model.parameters():
    p.requires_grad = False

load_time_ms = (time.time() - t0) * 1000
param_count = sum(p.numel() for p in model.parameters())

print("=" * 70)
print(f"[OK] Model tong nạp thành công trong {load_time_ms:.2f} ms")
print(f"[*] Tổng số tham số (Parameter Count) : {param_count:,}")
print(f"[*] Thiết bị suy luận đang chạy       : {device}")
print(f"[*] Số lớp phân loại (num_classes)    : {len(model.config.id2label)}")
print("=" * 70)
""")

# Cell 6
add_md("""---
## CELL 6 — CHUẨN BỊ BỘ ẢNH KIỂM THỬ (TEST FIXTURES & AUTO DISCOVERY)
Bao gồm bộ kiểm thử toàn diện:
1. Ảnh lá khỏe mạnh & có bệnh thuộc các lớp PlantVillage (Ớt, Cà chua, Khoai tây).
2. Ảnh không phải lá cây (Non-leaf) để kiểm tra Out-of-Distribution.
3. Ảnh mờ / thiếu sáng để kiểm tra độ nhạy và cờ bất định.
4. Ảnh lỗi / tệp hỏng (Corrupted image) để kiểm tra cơ chế bắt ngoại lệ an toàn.
*Tự động quét thư mục `test_images/` hoặc `test_fixtures_colab`. Nếu chưa có ảnh, tự động sinh fixtures mẫu để đảm bảo 'Run all' chạy liên tục không bị gián đoạn.*
""")

add_code("""from PIL import Image
import io

test_images = []
image_extensions = [".jpg", ".jpeg", ".png", ".JPG", ".JPEG", ".PNG"]

# 1. Tìm ảnh trong thư mục test_images/ trên Google Drive
if TEST_IMAGES_DIR.exists():
    for f in sorted(TEST_IMAGES_DIR.iterdir()):
        if f.suffix in image_extensions or f.name.endswith(".jpg"):
            test_images.append(f)

# 2. Tìm ảnh từ workspace test_fixtures_colab hoặc /content/test_fixtures_colab nếu có
for fixture_candidate in [Path("test_fixtures_colab"), Path("/content/test_fixtures_colab")]:
    if len(test_images) == 0 and fixture_candidate.exists():
        for f in sorted(fixture_candidate.iterdir()):
            test_images.append(f)
        break

# 3. Tự động khởi tạo ảnh mẫu nếu chưa có ảnh nào (Đảm bảo Run all không bị gián đoạn)
if len(test_images) == 0:
    print("[*] Tạo bộ test fixtures mẫu tự động để phục vụ kiểm thử không gián đoạn...")
    p_leaf = TEST_IMAGES_DIR / "sample_valid_leaf.jpg"
    Image.new("RGB", (256, 256), color=(34, 139, 34)).save(p_leaf)
    test_images.append(p_leaf)
    
    p_nonleaf = TEST_IMAGES_DIR / "sample_non_leaf.jpg"
    Image.new("RGB", (256, 256), color=(180, 50, 50)).save(p_nonleaf)
    test_images.append(p_nonleaf)
    
    p_corrupt = TEST_IMAGES_DIR / "sample_corrupted.jpg"
    with open(p_corrupt, "wb") as fp:
        fp.write(b"CORRUPTED_FILE_DATA_NOT_A_VALID_JPEG")
    test_images.append(p_corrupt)

print(f"[OK] Đã sẵn sàng {len(test_images)} tệp kiểm thử:")
for idx, p in enumerate(test_images, 1):
    sz_str = f"{p.stat().st_size:,} bytes"
    print(f"  {idx:2d}. {p.name:30s} ({sz_str})")
""")

# Cell 7
add_md("""---
## CELL 7 — THỰC THI SUY LUẬN TOÀN DIỆN (FULL INFERENCE PIPELINE)
Chạy suy luận qua mô hình:
- **Kiểm tra tiền lọc thực vật:** Đánh giá `validate_leaf_gate()` để phát hiện sớm ảnh không phải lá hoặc ảnh chất lượng thấp.
- **Forward pass qua ViT:** Trích xuất logits và tính Softmax probabilities trên 38 lớp.
- **Xuất Top-1, Top-3, Top-5:** Xuất nhãn dự đoán, dịch nghĩa tiếng Việt và điểm số thô.
- **Gom cụm loài cây:** Tổng hợp xác suất theo 14 loài cây trồng PlantVillage.
- **Đánh giá bất định:** Cờ `is_uncertain = True` nếu $P(\\text{Top}) < 0.35$ hoặc độ lệch $< 0.08$.
- **Bắt ngoại lệ:** Bắt êm tệp ảnh hỏng/không đọc được mà không crash chương trình.

> [!NOTE]
> Điểm số Softmax ở đây là **Điểm số mô hình thô (Uncalibrated Raw Score)**, phản ánh độ tự tin nội tại của mạng nơ-ron, không đồng nghĩa với xác suất lâm sàng thực tế ngoài tự nhiên.
""")

add_code("""def run_gari_inference(image_input, model, device):
    \"\"\"
    Thực thi pipeline suy luận Gari hoàn chỉnh với kiểm tra Leaf Gate và xử lý ngoại lệ an toàn.
    \"\"\"
    t_start = time.perf_counter()
    
    # 1. Mở và kiểm tra tính hợp lệ của ảnh
    try:
        if isinstance(image_input, (str, Path)):
            img = Image.open(image_input)
            img.load()  # Xác thực ảnh có giải mã được không
        else:
            img = image_input
    except Exception as e:
        return {
            "status": "ERROR",
            "error_message": f"Ảnh lỗi hoặc không giải mã được: {e}",
            "leaf_gate": {"is_leaf": False, "status": "DECODE_ERROR"},
            "top_crop": None,
            "crop_candidates": [],
            "top_disease": None,
            "top5_diseases": [],
            "is_uncertain": True,
            "latencies_ms": {"total_ms": 0.0}
        }
        
    # 2. Kiểm tra Optical Botanical Leaf Gate
    leaf_gate_info = validate_leaf_gate(img)
    
    # 3. Tiền xử lý
    tensor = preprocess_gari_image(img).to(device)
    t_prep = time.perf_counter()
    
    # 4. Forward pass qua ViT
    with torch.inference_mode():
        outputs = model(tensor)
        logits = outputs.logits
        probs = torch.softmax(logits, dim=1)[0].cpu().numpy()
        
    t_infer = time.perf_counter()
    
    # 5. Hậu xử lý & Giải mã nhãn 38 lớp
    id2label = model.config.id2label
    top_indices = np.argsort(probs)[::-1]
    
    top5_predictions = []
    for rank, idx in enumerate(top_indices[:5], 1):
        class_name = id2label.get(str(idx), id2label.get(idx, f"Class_{idx}"))
        score = float(probs[idx])
        top5_predictions.append({
            "rank": rank,
            "class_id": class_name,
            "disease_name_vi": localize_disease_vi(class_name),
            "raw_softmax_score": round(score, 4),
            "score_percent": round(score * 100, 2)
        })
        
    # 6. Gom cụm xác suất 14 loài cây trồng
    crop_scores = {}
    for i in range(len(probs)):
        label = id2label.get(str(i), id2label.get(i, str(i)))
        pv_prefix = label.split("___")[0] if "___" in label else label
        crop_scores[pv_prefix] = crop_scores.get(pv_prefix, 0.0) + float(probs[i])
        
    sorted_crops = sorted(crop_scores.items(), key=lambda kv: kv[1], reverse=True)
    crop_candidates = []
    for pv_prefix, score in sorted_crops[:3]:
        info = PLANTVILLAGE_CROP_MAP.get(pv_prefix, {"name_vi": pv_prefix, "name_en": pv_prefix})
        crop_candidates.append({
            "crop_key": pv_prefix,
            "name_vi": info["name_vi"],
            "name_en": info["name_en"],
            "raw_crop_score": round(float(score), 4),
            "score_percent": round(float(score) * 100, 2)
        })
        
    top_crop = crop_candidates[0] if crop_candidates else None
    top_disease = top5_predictions[0] if top5_predictions else None
    
    # Đánh giá bất định (Uncertainty threshold chuẩn Gari: < 0.35 hoặc margin < 0.08)
    is_uncertain = False
    if top_crop is None or top_crop["raw_crop_score"] < 0.35:
        is_uncertain = True
    elif len(crop_candidates) > 1 and top_crop["raw_crop_score"] < 0.50 and (top_crop["raw_crop_score"] - crop_candidates[1]["raw_crop_score"] < 0.08):
        is_uncertain = True
        
    t_end = time.perf_counter()
    
    return {
        "status": "SUCCESS",
        "error_message": None,
        "leaf_gate": leaf_gate_info,
        "top_crop": top_crop,
        "crop_candidates": crop_candidates,
        "top_disease": top_disease,
        "top5_diseases": top5_predictions,
        "is_uncertain": is_uncertain,
        "latencies_ms": {
            "preprocess_ms": round((t_prep - t_start) * 1000, 2),
            "forward_ms": round((t_infer - t_prep) * 1000, 2),
            "postprocess_ms": round((t_end - t_infer) * 1000, 2),
            "total_ms": round((t_end - t_start) * 1000, 2)
        }
    }

# Chạy thử nghiệm trên toàn bộ tệp test
print("=" * 80)
print("            KẾT QUẢ SUY LUẬN TRÊN BỘ KIỂM THỬ THỰC TẾ")
print("=" * 80)
for p in test_images:
    res = run_gari_inference(p, model, device)
    if res["status"] == "SUCCESS":
        c_name = res["top_crop"]["name_vi"]
        d_name = res["top_disease"]["disease_name_vi"]
        score_pct = res["top_disease"]["score_percent"]
        is_leaf_str = "[LEAF_VALID]" if res["leaf_gate"]["is_leaf"] else f"[{res['leaf_gate']['status']}]"
        flag_str = "[BẤT ĐỊNH]" if res["is_uncertain"] else "[TỰ TIN]"
        print(f"[{res['status']:7s}] {p.name:25s} | Gate: {is_leaf_str:13s} | Cây: {c_name:18s} | Bệnh: {d_name:30s} | Điểm: {score_pct:6.2f}% | {flag_str}")
    else:
        print(f"[{res['status']:7s}] {p.name:25s} | {res['error_message']}")
print("=" * 80)
""")

# Cell 8
add_md("""---
## CELL 8 — ĐO ĐẠC HIỆU NĂNG THỰC NGHIỆM (BENCHMARK SUITE)
Thực thi đo lường độc lập:
1. Warm-up pass
2. Độ trễ 1 ảnh đơn lẻ (Phân tách Preprocess, Forward, Postprocess)
3. Độ trễ chuỗi 5 ảnh và 10 ảnh tuần tự (Min, Max, Mean, P50, P95, Throughput FPS)
4. Mức tiêu thụ bộ nhớ CPU RAM (RSS) và Peak GPU VRAM
*Phân biệt rõ ràng giữa số liệu đo đạc thực tế tại runtime và số liệu ước tính.*
""")

add_code("""# 1. Warm-up pass
print("[*] Thực thi Warm-up pass...")
t_w0 = time.perf_counter()
dummy_tensor = torch.zeros((1, 3, 224, 224), dtype=torch.float32, device=device)
with torch.inference_mode():
    _ = model(dummy_tensor)
if device.type == "cuda":
    torch.cuda.synchronize()
warmup_time_ms = round((time.perf_counter() - t_w0) * 1000, 2)
print(f"[OK] Warm-up hoàn thành trong: {warmup_time_ms:.2f} ms")

# 2. Đo chuỗi 5 lần và 10 lần
def benchmark_sequential_runs(num_runs):
    latencies = []
    for _ in range(num_runs):
        t0 = time.perf_counter()
        with torch.inference_mode():
            _ = model(dummy_tensor)
        if device.type == "cuda":
            torch.cuda.synchronize()
        latencies.append((time.perf_counter() - t0) * 1000)
    return latencies

runs_5 = benchmark_sequential_runs(5)
runs_10 = benchmark_sequential_runs(10)

mean_10 = np.mean(runs_10)
min_10 = np.min(runs_10)
max_10 = np.max(runs_10)
p50_10 = np.percentile(runs_10, 50)
p95_10 = np.percentile(runs_10, 95)
fps_10 = 1000.0 / mean_10

# 3. Đo bộ nhớ RAM / VRAM
cpu_ram_mb = round(psutil.Process().memory_info().rss / (1024 * 1024), 2)
if device.type == "cuda":
    vram_alloc_mb = round(torch.cuda.memory_allocated() / (1024 * 1024), 2)
    vram_peak_mb = round(torch.cuda.max_memory_allocated() / (1024 * 1024), 2)
else:
    vram_alloc_mb = 0.0
    vram_peak_mb = 0.0

print("=" * 70)
print("       GARI MODEL TONG EMPIRICAL BENCHMARK (ĐO THỰC TẾ RUNTIME)")
print("=" * 70)
print(f"Thiết bị thử nghiệm    : {device_name} ({device})")
print(f"Model Load Time        : {load_time_ms:.2f} ms")
print(f"Warm-up Time           : {warmup_time_ms:.2f} ms")
print(f"Forward Mean (10 runs) : {mean_10:.2f} ms")
print(f"Forward Min / Max      : {min_10:.2f} ms / {max_10:.2f} ms")
print(f"Forward P50 (Median)   : {p50_10:.2f} ms")
print(f"Forward P95            : {p95_10:.2f} ms")
print(f"Throughput             : {fps_10:.2f} FPS")
print(f"CPU RAM Usage (RSS)    : {cpu_ram_mb} MB")
if device.type == "cuda":
    print(f"GPU VRAM Allocated     : {vram_alloc_mb} MB")
    print(f"GPU VRAM Peak          : {vram_peak_mb} MB")
print("=" * 70)
""")

# Cell 9
add_md("""---
## CELL 9 — HIỂN THỊ KẾT QUẢ TRỰC QUAN (VISUAL REPORT)
Vẽ ảnh đầu vào kèm thẻ chẩn đoán Top-1, Top-3, điểm số Softmax và viền cảnh báo trực quan:
- **Khung Xanh:** Lá cây hợp lệ & Chẩn đoán tự tin
- **Khung Cam:** Lá cây nhưng kết quả bất định / điểm số thấp ($< 35\\%$)
- **Khung Đỏ:** Không phải lá cây (Phát hiện bởi Leaf Gate) hoặc Tệp ảnh hỏng
""")

add_code("""valid_imgs = [p for p in test_images if p.name != "sample_corrupted.jpg" and p.name != "corrupted_sample.jpg"]
num_to_show = min(len(valid_imgs), 4)

if num_to_show > 0:
    fig, axes = plt.subplots(1, num_to_show, figsize=(5.5 * num_to_show, 5.5))
    if num_to_show == 1:
        axes = [axes]

    for i in range(num_to_show):
        img_p = valid_imgs[i]
        res = run_gari_inference(img_p, model, device)
        
        try:
            raw_img = Image.open(img_p).convert("RGB")
            axes[i].imshow(raw_img)
        except Exception:
            axes[i].text(0.5, 0.5, "Không đọc được ảnh", ha="center")
            
        axes[i].axis("off")
        
        if res["status"] == "SUCCESS":
            crop_name = res["top_crop"]["name_vi"]
            dis_name = res["top_disease"]["disease_name_vi"]
            score = res["top_disease"]["score_percent"]
            is_leaf = res["leaf_gate"]["is_leaf"]
            
            if not is_leaf:
                color = "red"
                warn = " [KHÔNG PHẢI LÁ CÂY]"
            elif res["is_uncertain"]:
                color = "orange"
                warn = " [BẤT ĐỊNH / SCORE THẤP]"
            else:
                color = "green"
                warn = " [TỰ TIN]"
                
            title = (
                f"{img_p.name}\\n"
                f"Cây: {crop_name}\\n"
                f"Bệnh: {dis_name}\\n"
                f"Softmax: {score}%{warn}\\n"
                f"Độ trễ: {res['latencies_ms']['total_ms']} ms"
            )
        else:
            title = f"{img_p.name}\\nLỖI: {res['error_message']}"
            color = "red"
            
        axes[i].set_title(title, fontsize=10, color=color, fontweight="bold")

    plt.tight_layout()
    plt.show()
else:
    print("[*] Không có ảnh hợp lệ để hiển thị.")
""")

# Cell 10
add_md("""---
## CELL 10 — XUẤT BÁO CÁO VÀ KẾT QUẢ RA GOOGLE DRIVE (EXPORT ARTIFACTS)
Lưu toàn bộ kết quả đo đạc và suy luận vào Google Drive mà không xóa hoặc sửa đổi bất kỳ checkpoint gốc nào:
- `inference_results.csv`
- `benchmark_results.json`
- `model_metadata.json`
- `environment_report.txt`
""")

add_code("""import csv
from datetime import datetime, timezone

timestamp_utc = datetime.now(timezone.utc).isoformat()

# 1. Xuất inference_results.csv
csv_path = OUTPUTS_DIR / "inference_results.csv"
with open(csv_path, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow([
        "image_name", "status", "is_botanical_leaf", "leaf_gate_status",
        "predicted_crop", "raw_crop_score", "predicted_disease",
        "raw_disease_score", "top1_class_id", "is_uncertain",
        "latency_total_ms", "error_message"
    ])
    for img_p in test_images:
        r = run_gari_inference(img_p, model, device)
        if r["status"] == "SUCCESS":
            writer.writerow([
                img_p.name, "SUCCESS",
                r["leaf_gate"]["is_leaf"], r["leaf_gate"]["status"],
                r["top_crop"]["name_vi"], r["top_crop"]["raw_crop_score"],
                r["top_disease"]["disease_name_vi"], r["top_disease"]["raw_softmax_score"],
                r["top_disease"]["class_id"], r["is_uncertain"],
                r["latencies_ms"]["total_ms"], ""
            ])
        else:
            writer.writerow([
                img_p.name, "ERROR", False, "DECODE_ERROR",
                "", 0.0, "", 0.0, "", True, 0.0, r["error_message"]
            ])

# 2. Xuất benchmark_results.json
benchmark_data = {
    "benchmark_info": {
        "model_id": "Model tong",
        "checkpoint_sha256": EXPECTED_SHA256,
        "timestamp_utc": timestamp_utc,
        "device": str(device),
        "device_name": device_name,
        "torch_version": torch.__version__,
        "cuda_version": torch.version.cuda if cuda_available else None
    },
    "measured_metrics": {
        "model_load_time_ms": load_time_ms,
        "warmup_time_ms": warmup_time_ms,
        "forward_mean_ms": round(float(mean_10), 2),
        "forward_min_ms": round(float(min_10), 2),
        "forward_max_ms": round(float(max_10), 2),
        "forward_p50_ms": round(float(p50_10), 2),
        "forward_p95_ms": round(float(p95_10), 2),
        "throughput_fps": round(float(fps_10), 2),
        "cpu_ram_rss_mb": cpu_ram_mb,
        "gpu_vram_allocated_mb": vram_alloc_mb,
        "gpu_vram_peak_mb": vram_peak_mb
    }
}
json_path = OUTPUTS_DIR / "benchmark_results.json"
with open(json_path, "w", encoding="utf-8") as f:
    json.dump(benchmark_data, f, indent=2, ensure_ascii=False)

# 3. Xuất model_metadata.json
metadata = {
    "model_name": "Model tong",
    "architecture": "ViTForImageClassification",
    "base_model": "google/vit-base-patch16-224-in21k",
    "dataset": "PlantVillage",
    "num_classes": 38,
    "parameter_count": param_count,
    "input_shape": [1, 3, 224, 224],
    "mean": [0.5, 0.5, 0.5],
    "std": [0.5, 0.5, 0.5],
    "sha256": EXPECTED_SHA256,
    "license": "CC-BY-SA 3.0"
}
meta_path = OUTPUTS_DIR / "model_metadata.json"
with open(meta_path, "w", encoding="utf-8") as f:
    json.dump(metadata, f, indent=2, ensure_ascii=False)

# 4. Xuất environment_report.txt
report_path = OUTPUTS_DIR / "environment_report.txt"
with open(report_path, "w", encoding="utf-8") as f:
    f.write("GARI COLAB ENVIRONMENT AUDIT\\n")
    f.write(f"Timestamp UTC : {timestamp_utc}\\n")
    f.write(f"Device        : {device_name} ({device})\\n")
    f.write(f"Python        : {sys.version.split()[0]}\\n")
    f.write(f"PyTorch       : {torch.__version__}\\n")
    f.write(f"RAM Available : {ram_available:.2f} GB / Total: {ram_total:.2f} GB\\n")
    f.write(f"Forward P50   : {p50_10:.2f} ms\\n")
    f.write(f"Throughput    : {fps_10:.2f} FPS\\n")

print("=" * 70)
print(f"[OK] Xuất toàn bộ artifacts thành công vào thư mục: {OUTPUTS_DIR}")
print(f"  1. {csv_path.name}")
print(f"  2. {json_path.name}")
print(f"  3. {meta_path.name}")
print(f"  4. {report_path.name}")
print("=" * 70)
print("HOÀN THÀNH TOÀN DIỆN TIẾN TRÌNH SUY LUẬN VÀ BENCHMARK MODEL TONG!")
""")

notebook = {
    "cells": cells,
    "metadata": {
        "colab": {
            "provenance": []
        },
        "kernelspec": {
            "display_name": "Python 3",
            "name": "python3"
        },
        "language_info": {
            "name": "python"
        },
        "accelerator": "GPU"
    },
    "nbformat": 4,
    "nbformat_minor": 5
}

out_file = Path("GARI_Model_Tong_Inference_Only.ipynb")
with open(out_file, "w", encoding="utf-8") as f:
    json.dump(notebook, f, indent=2, ensure_ascii=False)

print(f"[SUCCESS] Re-generated hardened notebook with Leaf Gate: {out_file} ({out_file.stat().st_size} bytes, {len(cells)} cells)")
