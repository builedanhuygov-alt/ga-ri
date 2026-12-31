# GARI — SO SÁNH PHƯƠNG ÁN HẠ TẦNG ĐÁM MÂY & BÀI TOÁN CHI PHÍ (COST & INFRASTRUCTURE MATRIX)

**Tài liệu:** `GARI_CLOUD_INFRASTRUCTURE_COST_COMPARISON.md`  
**Phiên bản:** 1.0  
**Tác giả:** Principal Cloud Architect & ML Infrastructure Engineer  
**Trọng tâm:** Tối ưu hóa hiệu năng suy luận 51 mô hình AI (5.16 GB) với ngân sách tối thiểu và độ tin cậy cao nhất.

---

## 1. Yêu cầu Hệ thống Tối thiểu (Hardware Requirements Baseline)

Để vận hành ổn định bộ 51 mô hình AI của Gari phục vụ sản xuất:
- **Dung lượng lưu trữ mô hình:** Tối thiểu **15 GB NVMe** (5.16 GB trọng số safetensors + hệ điều hành Ubuntu + Docker image + thư viện PyTorch/Torchvision).
- **Bộ nhớ RAM tối thiểu:** **8 GB RAM** (Hệ điều hành + FastAPI: ~1.2 GB; Giữ ấm 4 mô hình đồng thời: ~2.0 GB; Đỉnh suy luận: ~2.5 GB; Đệm I/O hệ thống: ~1.5 GB).
- **Bộ vi xử lý (CPU):** Tối thiểu **4 vCPU** (Kiến trúc x86_64 hiện đại hỗ trợ tập lệnh AVX2/FMA3 để tăng tốc ma trận PyTorch).
- **Băng thông mạng:** Tối thiểu **1 TB/tháng** (Ước tính 50,000 lượt chẩn đoán/tháng $\times$ 1.5 MB ảnh = 75 GB/tháng).

---

## 2. Ma trận So sánh 4 Phương án Hạ tầng (Options Evaluation Matrix)

Dưới đây là bảng đối soát chi tiết 4 phương án hạ tầng dựa trên bảng giá chính thức công khai của các nhà cung cấp uy tín (Hetzner, DigitalOcean, RunPod, Google Cloud):

| Tiêu chí đánh giá | Phương án A: VPS CPU + Cloudflare Named Tunnel | Phương án B: VPS CPU + Direct Reverse Proxy (Nginx) | Phương án C: Cloud GPU Instance (RunPod / Lambda) | Phương án D: Serverless Container (Cloud Run / Render) |
|---|---|---|---|---|
| **Mô hình triển khai** | **Hetzner Cloud CPX31** hoặc **DigitalOcean Droplet** + `cloudflared` | VPS + Nginx/Caddy + Let's Encrypt SSL công khai | Dedicated Pod (NVIDIA RTX 3070/4000) trên RunPod | Google Cloud Run hoặc Render Web Service |
| **Chi phí cố định (Tháng)** | **Hetzner CPX31:** **€13.90 (~$15.00/tháng)**<br>*(4 vCPU AMD, 8 GB RAM, 160 GB NVMe, 20 TB Traffic)*<br>Hoặc **DO:** **$48.00/tháng** | **~$17.00 - $52.00/tháng** (Phí VPS + Phí IPv4 tĩnh công khai ~$2-4/tháng) | **$144.00 - $216.00/tháng** ($0.20 - $0.30/giờ $\times$ 720h chạy liên tục 24/7) | **Render:** **$85.00/tháng** (8 GB RAM)<br>**Cloud Run:** ~$45.00/tháng (min-instances=1) |
| **Chi phí biến đổi** | $0 (Băng thông qua Cloudflare Tunnel hoàn toàn miễn phí) | Băng thông vượt mức (nếu có) | Phí lưu trữ Volume: ~$0.10/GB/tháng $\approx$ $2.00/tháng | Phí CPU allocation theo giây + Phí Egress mạng Vercel/GCP |
| **Tổng chi phí ước tính** | **~$15.00 / tháng (~380,000 VNĐ)** | **~$18.00 / tháng (~455,000 VNĐ)** | **~$150.00 - $220.00 / tháng (~3.8 - 5.5 triệu VNĐ)** | **~$50.00 - $85.00 / tháng (~1.2 - 2.1 triệu VNĐ)** |
| **Cấu hình phần cứng** | 4 vCPU AMD EPYC, 8 GB RAM, 160 GB NVMe SSD | 4 vCPU, 8 GB RAM, 80-160 GB SSD | 1 GPU (8-16 GB VRAM), 4 vCPU, 16 GB RAM | 4 vCPU, 8 GB RAM (Virtual Container) |
| **Lưu trữ 51 Models** | Lưu trực tiếp trên NVMe SSD tốc độ cao (đọc tuần tự >2 GB/s) | Lưu trực tiếp trên SSD | Network Volume hoặc Local NVMe Pod | Rất khó: Container image phình to >8 GB hoặc mount GCS FUSE cực chậm |
| **Cold-start Latency** | **< 0.5s** (Model được nạp sẵn vào RAM khi server boot) | **< 0.5s** (Model nạp sẵn vào RAM) | **< 0.2s** (VRAM siêu tốc) | **30s – 60s** (Mỗi lần container scale từ 0 phải kéo image 8 GB) |
| **Tốc độ suy luận (ViT)** | **~250ms – 340ms** (CPU float32 / int8) | **~250ms – 340ms** (CPU float32 / int8) | **~15ms – 25ms** (GPU CUDA Tensor Cores) | **~300ms – 500ms** (CPU ảo hóa) |
| **Khả năng phục vụ đồng thời** | 4 – 8 request suy luận/giây (với worker pool) | 4 – 8 request suy luận/giây | 30 – 50 request suy luận/giây | Tự động scale container (nhưng chi phí tăng vọt) |
| **Bảo mật mạng** | **RẤT CAO:** Không mở cổng 80/443, không lộ IP máy chủ, chống DDoS tự động | **TRUNG BÌNH:** Phải mở cổng 80/443, tự quản lý tường lửa UFW và chứng chỉ SSL | **TRUNG BÌNH:** Cần quản lý SSH key và proxy endpoint | **CAO:** Quản lý bởi Google/Render |
| **Sao lưu dữ liệu** | Đơn giản: Litestream replicate SQLite sang R2 định kỳ | Tự viết script backup rsync/cron | Khá phức tạp với Ephemeral Pods | Phải dùng Managed Database ngoài |
| **Độ phức tạp triển khai** | **THẤP:** Cài đặt 1 file Docker Compose + 1 systemd service tunnel | **TRUNG BÌNH:** Cấu hình Certbot SSL, Nginx vhost, DNS A-Record | **TRUNG BÌNH:** Cần cấu hình NVIDIA Container Toolkit và CUDA | **RẤT CAO:** Đóng gói image 8GB, xử lý cache layers, tối ưu cold-start |

---

## 3. Phân tích Chi tiết Tối ưu hóa ML Serving (Phase C)

### 3.1. Nguyên nhân Gốc rễ của Độ trễ 36.1 giây (Cold-Start Root Cause Analysis)

Trong đợt smoke test, mô hình toàn cục `Model tong` (ViT-Base PlantVillage, 327.43 MB) mất tới 36.1 giây để hoàn tất nạp. Phân rã nguyên nhân kỹ thuật:

1. **Bộ nhớ đệm bị dỡ bỏ (Cache Eviction):**
   - File `gari_model_lifecycle.py` đặt mặc định `MODEL_IDLE_TIMEOUT_SECONDS = 120` và `MAX_CACHED_MODELS = 1`. Sau 2 phút không có request, tiến trình background cleaner tự động gọi `gc.collect()` và xóa model khỏi RAM.
2. **Khởi tạo Eager của PyTorch:**
   - Việc deserialize file `model.safetensors` trên Windows sử dụng single-thread I/O mặc định.
   - Quá trình phân bổ bộ nhớ cho 86 triệu tham số (Float32) và khởi tạo đồ thị tính toán 12 khối Transformer Attention trên CPU mất nhiều chu kỳ CPU.
3. **Cờ `MODEL_PRELOAD_ENABLED = false`:**
   - Hệ thống khởi động nhưng không nạp mô hình vào RAM ngay, dồn toàn bộ gánh nặng nạp 327 MB vào lượt request đầu tiên của người dùng thật.

### 3.2. Giải pháp Tối ưu hóa Tốc độ Phục vụ trên VPS CPU

Không cần nâng cấp lên GPU đắt đỏ, các điều chỉnh sau sẽ giảm độ trễ cold-start từ 36s xuống **dưới 1 giây**:

```mermaid
graph LR
    A["Khởi động VPS / Backend"] --> B["Bật MODEL_PRELOAD_ENABLED=true"]
    B --> C["Tự động nạp sẵn Global ViT vào RAM<br/>(327MB mất ~15s lúc boot, người dùng không chờ)"]
    C --> D["Mở cổng đón Traffic"]
    D --> E["Tăng MAX_CACHED_MODELS = 4"]
    E --> F["Giữ vĩnh viễn Global ViT + Tomato + Rice + Maize trong RAM (~1.8GB)"]
    F --> G["Độ trễ phục vụ người dùng: 100% WARM INFERENCE (250ms - 340ms)"]
```

1. **Bật Preload khi Boot:** Đặt biến môi trường `MODEL_PRELOAD_ENABLED=true` trong Dockerfile/Systemd. Khi container khởi động, server nạp trước `Model tong` vào RAM. Khi endpoint `/api/health` trả về `200 OK`, mô hình đã ở trạng thái `READY`. Người dùng đầu tiên nhận kết quả ngay trong ~300ms.
2. **Tăng Slot Cache Đa Model:** Đặt `MAX_CACHED_MODELS=4` và `MODEL_IDLE_TIMEOUT_SECONDS=86400` (24 giờ). Với VPS 8 GB RAM, việc giữ 4 model chiếm chưa tới 2.5 GB RAM, giúp các cây trồng phổ biến nhất luôn sẵn sàng phục vụ.
3. **Cấu hình Đa luồng CPU:** Gọi `torch.set_num_threads(4)` trong `gari_inference_engine.py` để tận dụng 100% năng lực 4 lõi CPU AMD EPYC khi nhân ma trận.
4. **Tiềm năng ONNX Runtime (Giai đoạn nâng cao):** Export các model safetensors sang định dạng ONNX (`onnxruntime`) với tập lệnh tối ưu AVX-512/OpenVINO. Giảm kích thước model thêm 30% và tăng tốc suy luận CPU lên gấp 2.5 lần (~100ms/ảnh) mà không suy giảm độ chính xác.

---

## 4. Đề xuất Lựa chọn Hạ tầng (Infrastructure Decision)

### 4.1. Phương án Chính (Primary Recommendation): **PHƯƠNG ÁN A**
- **Nhà cung cấp:** **Hetzner Cloud (Gói CPX31)** hoặc **DigitalOcean Droplet (4 vCPU / 8 GB RAM)**.
- **Kết nối:** **Cloudflare Zero-Trust Named Tunnel**.
- **Lý do lựa chọn:**
  1. **Chi phí tối ưu tuyệt đối:** Chỉ **~$15/tháng** (~380,000 VNĐ), phù hợp ngân sách dự án nông nghiệp.
  2. **Bảo mật tuyệt đối:** Không cần mở cổng firewall, không lộ IP server, ngăn chặn triệt để tấn công mạng từ Internet.
  3. **Độ ổn định cao:** Cloudflare Named Tunnel chạy dưới dạng service ngầm tự phục hồi kết nối trong < 3 giây nếu mạng gián đoạn.
  4. **Dung lượng đĩa thoải mái:** 160 GB NVMe SSD dư sức chứa toàn bộ 5.16 GB model và hàng chục năm dữ liệu SQLite/PostgreSQL.

### 4.2. Phương án Dự phòng (Secondary / Fallback Recommendation): **PHƯƠNG ÁN B**
- **Nhà cung cấp:** **DigitalOcean / Vultr / Linode (Compute Plan)**.
- **Kết nối:** **Reverse Proxy Nginx + Certbot Let's Encrypt**.
- **Kịch bản áp dụng:** Khi Cloudflare Zero-Trust Tunnel gặp sự cố chính sách hoặc hạn chế kết nối tại một số vùng mạng nông thôn tại Việt Nam. Khi đó, cấu hình một domain phụ trỏ trực tiếp IP VPS qua Nginx có TLS 1.3.