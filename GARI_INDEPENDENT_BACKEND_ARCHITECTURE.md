# GARI — KIẾN TRÚC BACKEND ĐỘC LẬP & THIẾT KẾ KHẮC PHỤC PRODUCTION

**Tài liệu:** `GARI_INDEPENDENT_BACKEND_ARCHITECTURE.md`  
**Phiên bản:** 1.0 (Production Remediation Architecture)  
**Tác giả:** Principal Cloud Architect, ML Infrastructure Engineer & Senior Backend Engineer  
**Trạng thái:** ARCHITECTURAL DESIGN (READ-ONLY)  
**Phạm vi hệ thống:** Gari AgriTech AI Platform (Web, API Gateway, ML Inference, Relational Database)

---

## 1. Kết quả Khảo sát Kiến trúc Hiện tại (Source Architecture Audit)

Dựa trên kết quả khảo sát trực tiếp mã nguồn trong workspace `D:\leaf-diseases-detector-main`:

### 1.1. Bảng Kiểm kê Hiện trạng Kỹ thuật

| Thành phần | Hiện trạng thực tế | Đặc tả kỹ thuật & Quy mô | Mức độ phụ thuộc Laptop |
|---|---|---|:---:|
| **FastAPI Backend** | `api_server.py` | **390 endpoints** (AI Inference, Quota, Nông trại, Lô đất, Lịch nông vụ, B2B Organizations, Vouchers, Admin, Chat, Privacy GDPR). | **100% Phụ thuộc** |
| **Kho Mô hình AI** | Thư mục `models/` | **51 mô hình AI** (58 thư mục con), tổng dung lượng đĩa: **`5,164.32 MB (~5.16 GB)`**. Mô hình lớn nhất: `Model tong 2 (vip)` (370.82 MB), `Model tong` (327.43 MB), 49 mô hình cây trồng ~94.4 MB/model. | **100% Phụ thuộc** |
| **Cơ chế Quản lý Model** | `gari_model_lifecycle.py` | `ModelLifecycleManager`: Quản lý nạp theo yêu cầu (On-Demand), giới hạn LRU cache `MAX_CACHED_MODELS=1`, `MODEL_IDLE_TIMEOUT_SECONDS=120`, `MAX_PROCESS_MEMORY_MB=2800`. | **100% Phụ thuộc** |
| **Cơ sở dữ liệu Nghiệp vụ** | `database/disease_detector.db` | **SQLite (87 bảng quan hệ)**, chứa **3,662 users**, **652 farms**, **549 plots**, **408 organizations**, **680 diagnoses**, **4,191 sessions**. Kết nối cục bộ. | **100% Phụ thuộc** |
| **Anti-Replay Nonce Store** | `database/gateway_replay_nonces.db` | **SQLite (WAL mode)**, bảng `gateway_nonces` (18 rows). Lưu nonce chống tấn công phát lại trong cửa sổ 300 giây. | **100% Phụ thuộc** |
| **Đường truyền Kết nối** | Cloudflare Quick Tunnel | `cloudflared.exe tunnel --url http://127.0.0.1:8000`. Quick Tunnel tạm thời, đổi URL ngẫu nhiên (`*.trycloudflare.com`) mỗi lần chạy, không SLA. | **100% Phụ thuộc** |
| **Frontend UI** | Vercel Edge CDN | HTML5, CSS3, Vanilla JS, PWA responsive desktop/mobile. | Độc lập (Cloud) |
| **Auth Server** | Vercel Functions (`api/index.py`) | Microservice xác thực người dùng, kết nối **Neon PostgreSQL** qua `DATABASE_URL` (quản lý bảng `user`, `session`, `security_event`). | Độc lập (Cloud) |
| **Edge Gateway Proxy** | Vercel Serverless (`api/[...path].js`) | Proxy ký HMAC-SHA256 (`GARI_GATEWAY_SECRET`), quản lý cookie `gari_guest`, chuyển tiếp sang `VERCEL_BACKEND_API_URL`. | Độc lập (Cloud) |

---

### 1.2. Sơ đồ Kiến trúc Phân tầng Hiện tại (Mermaid)

```mermaid
graph TD
    subgraph ClientLayer ["1. TẦNG KHÁCH HÀNG (Clients)"]
        UserBrowser["Trình duyệt Nông dân / Mobile PWA"]
        B2BClients["Hệ thống Đối tác B2B (API Keys)"]
    end

    subgraph VercelCloud ["2. VERCEL CLOUD (Singapore sin1) — ĐỘC LẬP"]
        VercelCDN["Vercel Edge Network (CDN)"]
        AuthServer["Auth Server (api/index.py)"]
        EdgeProxy["Edge Gateway Proxy (api/[...path].js)<br/>• Ký HMAC-SHA256<br/>• Quản lý gari_guest cookie"]
        NeonDB[("Neon Cloud PostgreSQL<br/>(3 tables: user, session, security_event)")]
        
        VercelCDN --> EdgeProxy
        VercelCDN --> AuthServer
        AuthServer --> NeonDB
    end

    subgraph InternetBridge ["3. ĐƯỜNG DẪN TẠM THỜI — ĐIỂM NGHẼN RỦI RO"]
        QuickTunnel["Cloudflare Quick Tunnel (trycloudflare.com)<br/>⚠️ Đổi URL ngẫu nhiên khi restart<br/>⚠️ Không có SLA Uptime"]
    end

    subgraph LocalLaptop ["4. MÁY TRẠM CÁ NHÂN (Windows Laptop) — ĐANG GÁNH 100% LOGIC"]
        CFDaemon["cloudflared.exe daemon"]
        FastAPIApp["FastAPI AI Backend (Port 8000)<br/>• 390 Endpoints nghiệp vụ<br/>• Gateway HMAC Middleware Verification"]
        
        subgraph StorageEngine ["Lưu trữ Cục bộ (Local Disk D:)"]
            ModelZoo["51 AI Model Assets (5.16 GB)<br/>• ViT-Base (327MB)<br/>• 49 Crop Models (~94MB/model)"]
            SQLiteBiz[("disease_detector.db<br/>87 Tables | 3662 Users | 652 Farms")]
            SQLiteNonce[("gateway_replay_nonces.db<br/>WAL Mode Replay Nonces")]
        end
        
        CFDaemon --> FastAPIApp
        FastAPIApp --> ModelZoo
        FastAPIApp --> SQLiteBiz
        FastAPIApp --> SQLiteNonce
    end

    UserBrowser --> VercelCDN
    B2BClients --> EdgeProxy
    EdgeProxy -.->|VERCEL_BACKEND_API_URL| QuickTunnel
    QuickTunnel -.-> CFDaemon

    classDef cloud fill:#e1f5fe,stroke:#0288d1,stroke-width:2px;
    classDef danger fill:#ffebee,stroke:#c62828,stroke-width:2px;
    classDef client fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px;
    
    class VercelCloud,NeonDB,VercelCDN,AuthServer,EdgeProxy cloud;
    class LocalLaptop,QuickTunnel,CFDaemon,FastAPIApp,ModelZoo,SQLiteBiz,SQLiteNonce danger;
    class ClientLayer,UserBrowser,B2BClients client;
```

---

## 2. Kiến trúc Mục tiêu Độc lập 24/7 (Target Architecture Design)

Để đưa Gari sang trạng thái vận hành độc lập hoàn toàn, không phụ thuộc vào máy tính cá nhân, hệ thống được thiết kế lại theo mô hình **Cloud-Native Decoupled Inference Tier**:

```mermaid
graph TD
    subgraph ClientTier ["Client Tier"]
        Browser["Web & Mobile Clients"]
    end

    subgraph EdgeTier ["Vercel Edge & Auth Tier (Managed Global)"]
        Frontend["Vercel Frontend (Next/Static)"]
        EdgeGateway["Vercel Edge Proxy (api/[...path].js)<br/>HMAC-SHA256 Signing"]
        AuthSvc["Auth Service (Vercel Serverless)"]
        NeonDB[("Neon Managed PostgreSQL")]
        
        Frontend --> EdgeGateway
        Frontend --> AuthSvc
        AuthSvc --> NeonDB
    end

    subgraph SecurityTransit ["Zero-Trust Security Transit"]
        CFNamedTunnel["Cloudflare Named Tunnel<br/>CNAME: api-ai.gari.vn<br/>• Static Endpoint cố định<br/>• Encrypted TLS Tunnel<br/>• Zero Inbound Ports Open"]
    end

    subgraph CloudBackendTier ["Dedicated Cloud Backend Tier (Linux Dedicated VM / VPS)"]
        CFTunnelClient["cloudflared Service (systemd)"]
        
        subgraph DockerWorkerPool ["Worker Runtime (Containerized)"]
            GunicornUvicorn["FastAPI Cluster (Uvicorn Workers)"]
            ModelServer["Gari Optimized Model Server<br/>• Warm Preloaded Global ViT<br/>• Multi-Model Memory Cache (4 slots)<br/>• ONNX Runtime / PyTorch Thread Tuning"]
        end
        
        subgraph DataPersistence ["Persistent Storage"]
            ModelVolume[("Model Zoo NVMe Volume<br/>(51 Models / 5.16 GB)")]
            SQLiteDB[("Primary Database Engine<br/>• Option 1: SQLite + Litestream to R2<br/>• Option 2: Migrated to PostgreSQL")]
            NonceStore[("gateway_replay_nonces.db<br/>(Local Fast WAL)")]
        end

        CFTunnelClient --> GunicornUvicorn
        GunicornUvicorn --> ModelServer
        ModelServer --> ModelVolume
        GunicornUvicorn --> SQLiteDB
        GunicornUvicorn --> NonceStore
    end

    subgraph CloudBackupTier ["Cloud Disaster Recovery (Cold Storage)"]
        R2Backup[("Cloudflare R2 Storage<br/>• Continuous DB Snapshots<br/>• Model Weights Repository")]
    end

    Browser --> Frontend
    EdgeGateway -->|Fixed Hostname| CFNamedTunnel
    CFNamedTunnel --> CFTunnelClient
    SQLiteDB -.->|Continuous Replication| R2Backup

    classDef edge fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px;
    classDef transit fill:#fff3e0,stroke:#ef6c00,stroke-width:2px;
    classDef backend fill:#e3f2fd,stroke:#1565c0,stroke-width:2px;
    
    class EdgeTier,Frontend,EdgeGateway,AuthSvc,NeonDB edge;
    class SecurityTransit,CFNamedTunnel transit;
    class CloudBackendTier,CFTunnelClient,DockerWorkerPool,GunicornUvicorn,ModelServer,DataPersistence,ModelVolume,SQLiteDB,NonceStore backend;
```

---

## 3. Chi tiết Thiết kế Các Thành phần Cốt lõi

### 3.1. Tầng Kết nối An toàn: Cloudflare Named Tunnel
- **Thay thế:** Loại bỏ hoàn toàn Quick Tunnel ngẫu nhiên (`trycloudflare.com`).
- **Triển khai:** Tạo một **Named Tunnel** thông qua tài khoản Cloudflare Zero Trust (hoàn toàn miễn phí):
  - Tunnel ID cố định: `gari-prod-backend-tunnel`
  - Hostname trỏ cố định: `api-ai.gari.vn` (hoặc `tunnel-prod.gari.vn`).
  - Cấu hình Vercel Production Environment:
    `VERCEL_BACKEND_API_URL = https://api-ai.gari.vn`
- **Lợi ích an ninh & vận hành:**
  1. Không bao giờ thay đổi URL khi backend khởi động lại.
  2. Không cần mở bất kỳ cổng nào (No open inbound ports, No public IP required trên VPS).
  3. Tích hợp sẵn Cloudflare DDoS Protection và WebSockets/HTTP2.

### 3.2. Tầng Máy chủ Tính toán & Nạp Model (Inference Tier)
- **Hệ điều hành:** Ubuntu 24.04 LTS (x86_64).
- **Cấu hình phần cứng khuyến nghị:** 4 vCPU, 8 GB RAM, 80–160 GB NVMe SSD.
- **Tiến trình quản lý:** Docker Compose hoặc `systemd` daemon tự khởi động khi boot (`Restart=always`).
- **Tối ưu hóa Bộ nhớ & Bộ nhớ đệm Model:**
  - Tăng `MAX_CACHED_MODELS` từ `1` lên `4` (Giữ đồng thời mô hình toàn cục ViT-Base 327MB và 3 mô hình cây trồng trọng điểm: Cà chua, Lúa, Ngô). Tổng dung lượng RAM chiếm dụng chỉ ~`1.8 GB` / 8 GB RAM.
  - Kích hoạt `MODEL_PRELOAD_ENABLED=true`: Nạp sẵn `Model tong` ngay khi server boot, triệt tiêu hoàn toàn 36 giây cold-start cho người dùng đầu tiên.
  - Cấu hình PyTorch: `torch.set_num_threads(4)` để tối ưu hóa tính toán ma trận đa nhân trên CPU.

### 3.3. Tầng Dữ liệu & Tính toàn vẹn (Database Tier)
- **Chiến lược Hai bước (Two-Phase Strategy):**
  - **Giai đoạn 1 (Fast Zero-Disruption Transition):** Giữ nguyên kiến trúc SQLite `disease_detector.db` (87 bảng) trên VPS, không thay đổi bất kỳ dòng code ORM nào. Tích hợp công cụ **Litestream** để replicate streaming liên tục từng thay đổi của SQLite sang **Cloudflare R2 Object Storage** (chi phí ~$0.015/tháng). Phục hồi dữ liệu (RPO < 1s, RTO < 30s).
  - **Giai đoạn 2 (Cloud-Native Consolidation):** Khi lưu lượng vượt quá 50 req/s, thực hiện migrate 87 bảng sang Neon PostgreSQL (gộp chung cụm với `auth-server`).

---

## 4. Đặc tả Quy chuẩn Giao tiếp & Ranh giới Tin cậy (Trust Boundary Protocol)

Toàn bộ các quy tắc bảo mật HMAC-SHA256 đã kiểm chứng trên Preview sẽ được kế thừa 100% lên Production:

```
Request Canonical String:
{METHOD}|{NORMALIZED_PATH}|{TIMESTAMP}|{NONCE}|{IDENTITY}

Headers:
X-Gari-Gateway-Timestamp: 1795195000
X-Gari-Gateway-Nonce:     5f8e3b2a-1c4d-4e9f-8a2b-3c4d5e6f7a8b
X-Gari-Gateway-Signature: <hmac_sha256_hex_digest>
X-Gari-Trusted-Guest:     <verified_guest_uuid>
```

- **Fail-Closed:** Nếu request đi thẳng vào VPS mà không qua Vercel Edge Proxy hoặc chữ ký không khớp $\rightarrow$ Từ chối lập tức với `HTTP 401`.
- **Cửa sổ hợp lệ:** $\pm 300$ giây.
- **Persistent Nonce Replay:** Ghi vào SQLite WAL `gateway_replay_nonces.db` tại VPS. Tái sử dụng nonce bị chặn với `HTTP 401 (REPLAY_ATTACK_DETECTED)`.

---

## 5. Kết luận Kiến trúc

Kiến trúc độc lập này giải quyết triệt để 100% các rủi ro vận hành đã nêu trong báo cáo readiness review:
1. Giải phóng hoàn toàn máy tính cá nhân.
2. Cố định hóa đường truyền kết nối bằng Cloudflare Named Tunnel.
3. Triệt tiêu lỗi cold-start 504 bằng cơ chế Warm Preload.
4. Bảo toàn nguyên vẹn 87 bảng dữ liệu và 3,662 tài khoản người dùng hiện có.
5. Giữ nguyên 100% API contract và độ chính xác của 51 mô hình AI.