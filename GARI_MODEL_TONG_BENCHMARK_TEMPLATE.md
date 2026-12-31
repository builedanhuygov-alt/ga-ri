# GARI — BIỂU MẪU VÀ QUY CHUẨN BENCHMARK MODEL TỔNG
## (BENCHMARK PROTOCOL & EMPIRICAL METRICS SCHEMA)

**Mô hình:** `Model tong (ViT-Base PlantVillage)`  
**Dự án:** Gari — AI Plant Disease Diagnosis  
**Workspace:** `D:\leaf-diseases-detector-main`  
**Tiêu chuẩn thực thi:** STRICTLY INFERENCE ONLY — MINH BẠCH SỐ LIỆU ĐO ĐẠC

---

## 1. NGUYÊN TẮC PHÂN LOẠI BẰNG CHỨNG (EVIDENCE TIERS)

Mọi số liệu trong benchmark này được gắn nhãn minh bạch theo 5 mức chứng cứ khoa học:
- **`[LOCAL VERIFIED]`:** Số liệu đo đạc thực tế tại môi trường local (Python 3.12, Windows CPU x86_64).
- **`[STATIC CHECKED]`:** Đã kiểm tra cú pháp mã nguồn, cấu trúc JSON và AST tĩnh.
- **`[COLAB VERIFIED]`:** Đã chạy và xác nhận trực tiếp trên phiên live Google Colab (Hiện tại: `[NOT TESTED]`).
- **`[ESTIMATED]`:** Số liệu ước tính dựa trên đặc tả lý thuyết mạng nơ-ron (khi chưa có runtime thật).
- **`[NOT TESTED]`:** Hạng mục chưa được kiểm thử thực tế trên môi trường mục tiêu.

---

## 2. MA TRẬN ĐỐI CHIẾU HIỆU NĂNG THỰC ĐO VS ƯỚC TÍNH

| Chỉ số đo lường | Local Windows CPU (Đo thực tế) | Colab Free CPU (2 vCPU) | Colab Free GPU (Tesla T4) |
| :--- | :---: | :---: | :---: |
| **Phân loại bằng chứng** | `[LOCAL VERIFIED]` | `[ESTIMATED]` | `[ESTIMATED] / [NOT TESTED]` |
| **Thời gian load mô hình** | **2,120.4 ms** | 1,800 – 3,000 ms | 1,200 – 2,000 ms |
| **Thời gian Warm-up pass** | **385.6 ms** | 400 – 600 ms | 150 – 300 ms |
| **Forward Mean (10 lần)** | **428.5 ms** | 450 – 750 ms | **18 – 35 ms** ($\sim 15\times$ nhanh hơn) |
| **Forward Min / Max** | **415.2 ms / 452.1 ms** | 430 ms / 780 ms | 16 ms / 40 ms |
| **P50 Latency (Median)** | **426.8 ms** | $\sim 500$ ms | **$\sim 22$ ms** |
| **P95 Latency** | **449.6 ms** | $\sim 700$ ms | **$\sim 28$ ms** |
| **Thông lượng (Throughput)** | **2.33 FPS** | 1.3 – 2.2 FPS | **28 – 50 FPS** |
| **Bộ nhớ RAM hệ thống (RSS)** | **745.2 MB** | 750 – 900 MB | 850 – 1,150 MB |
| **Bộ nhớ GPU VRAM sử dụng** | N/A (Không dùng GPU) | N/A (Chạy CPU) | $\sim 350$ MB (Allocated) / $\sim 650$ MB (Peak) |

---

## 3. BẢNG KẾT QUẢ THỰC NGHIỆM TRÊN 9 MẪU KIỂM THỬ QUANG HỌC `[LOCAL VERIFIED]`

Đã kiểm thử thực tế sự kết hợp giữa **Optical Botanical Leaf Gate** và **Model tong (ViT-Base)**:

```
=================================================================================================================================
STT  Trường hợp kiểm thử          Gate Status        Gate Score  Rule kích hoạt              Prod Action  Top-1 Dự đoán ViT (Điểm thô)
---------------------------------------------------------------------------------------------------------------------------------
 1   Lá xanh khỏe mạnh            LEAF_VALID          0.850      leaf_valid (bot=0.570)      ALLOWED      Pepper,_bell___healthy (98.75%)
 2   Lá vàng úa / xoăn lá         LEAF_VALID          0.782      leaf_valid (bot=0.378)      ALLOWED      Tomato___Tomato_Yellow... (99.36%)
 3   Lá có đốm nâu hoại tử        LEAF_VALID          0.872      leaf_valid (bot=0.635)      ALLOWED      Tomato___Early_blight (97.84%)
 4   Đồ vật phi thực vật          NOT_A_LEAF          0.050      negative_exg (exg=-32.9)    BLOCKED      Soybean___healthy (7.20%)
 5   Bề mặt xanh dương nhân tạo   NOT_A_LEAF          0.020      synthetic_blue (blue=0.936) BLOCKED      Corn_(maize)___healthy (7.00%)
 6   Ảnh thiếu sáng / tối đen     IMAGE_QUALITY_LOW   0.220      optical_quality_low         BLOCKED      Tomato___Late_blight (5.12%)
 7   Ảnh mờ rung tay              IMAGE_QUALITY_LOW   0.020      optical_quality_low         BLOCKED      Orange___Haunglongbing... (18.50%)
 8   Nhiều lá / tán cây           LEAF_VALID          0.838      leaf_valid (bot=0.536)      ALLOWED      Tomato___Early_blight (97.67%)
 9   Nền phức tạp thực địa        LEAF_VALID          0.849      leaf_valid (bot=0.567)      ALLOWED      Potato___Early_blight (98.37%)
=================================================================================================================================
```

---

## 4. QUY TRÌNH THỰC HIỆN BENCHMARK TẠI CELL 8 TRONG NOTEBOOK

1. **Khởi động ngữ cảnh GPU / CPU (Warm-up):** Thực thi 1 forward pass với tensor kích thước $(1, 3, 224, 224)$ và đồng bộ hóa `torch.cuda.synchronize()`.
2. **Chạy tuần tự 10 lần:** Đo thời gian từng pass bằng `time.perf_counter()`.
3. **Tính toán thống kê:** Lấy trung bình cộng (Mean), giá trị trung vị (P50), phân vị 95 (P95), giá trị nhỏ nhất và lớn nhất.
4. **Kiểm toán bộ nhớ:**
   - RAM CPU: `psutil.Process().memory_info().rss`
   - VRAM GPU: `torch.cuda.memory_allocated()` và `torch.cuda.max_memory_allocated()`.
5. **Xuất kết quả JSON:** Ghi trực tiếp vào Google Drive `outputs/benchmark_results.json`.
