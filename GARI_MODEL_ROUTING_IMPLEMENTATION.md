# GARI — SAFE MODEL ROUTING & BOTANICAL SCOPE IMPLEMENTATION

## 1. Executive Architecture Summary

Gari AI Plant Disease Diagnosis has replaced the legacy monolithic fallback paradigm with a **Safe Model Routing Architecture**. Under this architecture:
- Each agricultural crop is identified by a standardized taxonomy.
- Incoming images are directed solely to validated specialist neural networks.
- Monolithic or broad models (`Model tong`) are quarantined and restricted from processing unauthorized crops.
- Crops without dedicated disease models are intercepted with an explicit rejection state (`UNSUPPORTED_CROP`), preventing dangerous agricultural misdiagnoses.

---

## 2. Canonical Crop Registry & Taxonomy

The taxonomy is codified in `gari_crop_registry.py` under `CANONICAL_CROPS`. It establishes eight canonical agricultural targets:

| Canonical ID | Vietnamese Name | English Common Name | Scientific Taxonomy | Specialist Model | Has Disease Model? | Target Diseases / Scope |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `coffee` | Cà phê | Coffee | *Coffea canephora / arabica* | `models/Coffee` | **True** | Rỉ sắt (*Hemileia vastatrix*), Thán thư (*Colletotrichum*), Đốm mắt cua, Healthy |
| `black_pepper` | Hồ tiêu | Black Pepper | *Piper nigrum* | `models/Black_Pepper` | **True** | Chết nhanh (*Phytophthora*), Chết chậm (*Fusarium/Nematodes*), Thán thư, Healthy |
| `rice` | Lúa | Rice | *Oryza sativa* | `models/Rice` | **True** | Đạo ôn (*Pyricularia oryzae*), Đốm vằn (*Rhizoctonia solani*), Cháy bìa lá (*Xanthomonas*), Healthy |
| `tomato` | Cà chua | Tomato | *Solanum lycopersicum* | `models/Tomato` | **True** | Sương mai (*Phytophthora infestans*), Đốm lá vi khuẩn, Cuộn lá virus, Healthy |
| `maize` | Bắp / Ngô | Maize / Corn | *Zea mays* | `models/Maize` | **True** | Đốm lá lớn (*Exserohilum turcicum*), Gỉ sắt (*Puccinia sorghi*), Cháy lá, Healthy |
| `bell_pepper` | Ớt chuông | Bell Pepper / Sweet Pepper | *Capsicum annuum var. grossum* | `models/Model tong` (Scoped) | **True** | Đốm vi khuẩn (*Xanthomonas campestris*), Khỏe mạnh (2 classes only) |
| `chili` | Ớt cay | Chili Pepper / Hot Pepper | *Capsicum frutescens / annuum* | None | **False** | **UNSUPPORTED_CROP** (Thán thư ớt *Colletotrichum* is missing from PlantVillage) |
| `durian` | Sầu riêng | Durian | *Durio zibethinus* | None | **False** | **UNSUPPORTED_CROP** (Xì mủ *Phytophthora*, Đốm rong *Cephaleuros* require custom dataset) |

---

## 3. Botanical Safety Analysis: Eliminating Critical Traps

### 3.1. Black Pepper (*Piper nigrum*) vs Bell Pepper (*Capsicum annuum var. grossum*)
- **Botanical Conflict**: In Vietnamese, *Piper nigrum* is called "Hồ tiêu" or colloquially "Tiêu". In English, both are colloquially termed "Pepper". 
- **The Danger**: In legacy versions, selecting or querying "Pepper" frequently routed into the PlantVillage bell pepper classes (`Pepper,_bell___Bacterial_spot`). Black pepper belongs to the family **Piperaceae**, while bell pepper belongs to **Solanaceae**. Their leaf morphology, cellular structures, and pathology are completely different. Black pepper suffers primarily from Phytophthora foot rot and Nematodes, not bell pepper bacterial spot.
- **The Safe Implementation**:
  - `black_pepper` strictly aliases `"ho tieu"`, `"tieu"`, `"pepper"`, `"black pepper"`, and `"black_pepper"`.
  - It resolves exclusively to `models/Black_Pepper` (`convnext_small`).
  - Bell pepper must be explicitly requested via `"bell_pepper"` or `"ot chuong"`.

### 3.2. Chili Pepper (*Capsicum frutescens*) vs Bell Pepper (*Capsicum annuum*)
- **Botanical Conflict**: PlantVillage includes bell pepper (*Capsicum annuum var. grossum*), which has only two classes: `Bacterial_spot` and `healthy`. In Southeast Asia, hot chili crops (*Capsicum frutescens* or hot *Capsicum annuum*) are devastated by Anthracnose (*Colletotrichum capsici*) and Bacterial Wilt (*Ralstonia solanacearum*).
- **The Danger**: Passing chili leaves into bell pepper bacterial spot models creates high false positive rates for bacterial spot while completely missing lethal fungal anthracnose infections.
- **The Safe Implementation**:
  - `chili` (`"ot"`, `"ot cay"`, `"chili"`, `"hot pepper"`) is explicitly configured with `has_disease_model: False`.
  - When selected, the Crop Scope Gate immediately halts with `validation_state: "UNSUPPORTED_CROP"`, zero quota deduction, and an informative advisory for farmers.

### 3.3. Durian (*Durio zibethinus*) Quarantined
- Durian (*Malvaceae*) has no representative classes anywhere in PlantVillage.
- Marked explicitly with `has_disease_model: False`. Any request immediately yields `UNSUPPORTED_CROP` with zero quota deducted.

### 3.4. Eradication of Out-Of-Distribution (OOD) Fallback
- Requests specifying crops outside canonical definitions (e.g. `potato`, `apple`, `grape`, `unknown`) are terminated with `CROP_UNCONFIRMED`.
- The system **never** evaluates an unconfirmed crop against `Model tong`'s 38 classes.

---

## 4. Specialist ConvNeXt Model Architecture

The 5 core Vietnamese agricultural priorities are serviced by dedicated specialist models:
- Backbone: `convnext_small`
- Weights size: ~94.3 MB per model
- Checkpoint location: `models/<Crop_Name>/best_model.pt`
- Input shape: `(1, 3, 224, 224)`
- Normalization: ImageNet standard (`mean=[0.485, 0.456, 0.406]`, `std=[0.229, 0.224, 0.225]`)
- Lifecycle Management:
  - Loaded via `ModelLifecycleManager` with LRU eviction and memory bounds (`max_rss = 2800 MB`, `idle_timeout = 120s`).
  - Single-model hot cache avoids memory exhaustion on limited compute environments.

---

## 5. Strict Quarantining of `Model tong`

`models/Model tong` contains a 38-class ViT-Base checkpoint (327 MB). In this release:
1. `Model tong` is stripped of its role as a universal or default fallback.
2. It is called **only** via `run_bell_pepper_disease_model()` when `canonical_crop == "bell_pepper"`.
3. In `run_bell_pepper_disease_model()`, the 38 output logits are strictly masked and sliced down to the 2 bell pepper classes:
   - Index 18: `Pepper,_bell___Bacterial_spot`
   - Index 19: `Pepper,_bell___healthy`
4. Softmax is recomputed strictly over these two authorized classes.
5. All other 36 classes (Apple, Cherry, Corn, Grape, Peach, Potato, Strawberry, Tomato) are inaccessible via this route.

---

## 6. Execution Verification Matrix

| Input Crop Selection | Resolved Canonical Crop | Invoked Function | Loaded Model Weights | Status Code & Quota | Result |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `None` / `""` / `"auto"` | None | None | None | 422 / Gate Halt (0 Quota) | `CROP_UNCONFIRMED` |
| `"coffee"` / `"ca phe"` | `coffee` | `run_coffee_disease_model` | `models/Coffee` | 200 (1 Quota) | `DIAGNOSIS_AVAILABLE` |
| `"pepper"` / `"ho tieu"` | `black_pepper` | `run_black_pepper_disease_model`| `models/Black_Pepper` | 200 (1 Quota) | `DIAGNOSIS_AVAILABLE` |
| `"rice"` / `"lua"` | `rice` | `run_rice_disease_model` | `models/Rice` | 200 (1 Quota) | `DIAGNOSIS_AVAILABLE` |
| `"tomato"` / `"ca chua"`| `tomato` | `run_tomato_disease_model` | `models/Tomato` | 200 (1 Quota) | `DIAGNOSIS_AVAILABLE` |
| `"maize"` / `"ngo"` | `maize` | `run_corn_disease_model` | `models/Maize` | 200 (1 Quota) | `DIAGNOSIS_AVAILABLE` |
| `"bell_pepper"` | `bell_pepper` | `run_bell_pepper_disease_model`| `models/Model tong` (Scoped 2 classes) | 200 (1 Quota) | `DIAGNOSIS_AVAILABLE` |
| `"chili"` / `"ot"` | `chili` | None | None | Gate Halt (0 Quota) | `UNSUPPORTED_CROP` |
| `"durian"` / `"sau rieng"`| `durian` | None | None | Gate Halt (0 Quota) | `UNSUPPORTED_CROP` |
| `"potato"` / `"khoai tay"`| None | None | None | Gate Halt (0 Quota) | `CROP_UNCONFIRMED` |
