# GARI — FIELD BENCHMARK DATASET SCHEMA SPECIFICATION
**Document Reference:** `GARI-DATASET-SCHEMA-SPEC-V1`  
**Schema Implementation:** [field_schema.py](file:///d:/leaf-diseases-detector-main/research/field_benchmark/schemas/field_schema.py)  
**JSON Schema Standard:** [field_image_metadata_schema.json](file:///d:/leaf-diseases-detector-main/research/field_benchmark/schemas/field_image_metadata_schema.json)  
**Empty Manifest Template:** [sample_empty_manifest.csv](file:///d:/leaf-diseases-detector-main/research/field_benchmark/dataset/sample_empty_manifest.csv)

---

## 1. Schema Overview & Structural Hierarchy

Every image admitted into the Gari Field Benchmark must possess an immutable, standardized metadata record. This schema guarantees traceability from physical orchard row to final evaluation metric.

```
FieldImageMetadata Record
├── Identity & Lineage
│   ├── image_id (Unique String ID)
│   ├── file_path (Relative / Absolute Path)
│   ├── sha256_hash (64-character Hexadecimal)
│   └── capture_date (ISO 8601 Date: YYYY-MM-DD)
├── Botanical & Pathological Ground Truth
│   ├── crop_species (Botanical or English common name)
│   ├── disease_label (Standardized English diagnosis)
│   ├── disease_label_vi (Vietnamese localized diagnosis)
│   ├── disease_status (Healthy | Confirmed_Disease | Unknown | Multiple_Conditions | Uncertain)
│   ├── label_quality (Level_A | Level_B | Level_C)
│   ├── ground_truth_source (Diagnostic origin)
│   └── verification_status (Verified | Tentative | Unverified)
├── Field Collection Context & Spatial Partitioning
│   ├── collection_location_id (Farm / Site identifier)
│   ├── collection_session_id (Batch / Session identifier)
│   ├── specimen_id (Specific plant individual, optional)
│   ├── split (Development | Validation | Blind_Test)
│   └── consent_status (Licensing & farm permission)
└── Environmental & Sensor Conditions
    ├── lighting_condition (Sunlight | Overcast | Shade | Golden | Indoor | Backlit)
    ├── background_condition (Soil/Weeds | Canopy | Handheld | Backdrop)
    ├── camera_device (Hardware make/model)
    ├── image_quality (High | Medium | Low_Blur | Under_Over_Exposed)
    ├── leaf_visibility (Single_Leaf | Occluded | Clustered | Extreme_Close_Up)
    └── annotation_notes (Free-text observations)
```

---

## 2. Field Definitions & Type Constraints

| Field Name | Type | Allowed Values / Pattern | Mandatory | Validation Constraint / Rule |
| :--- | :---: | :--- | :---: | :--- |
| `image_id` | String | `^[A-Za-z0-9_\-]+$` | **Yes** | Primary key. Must be strictly unique across entire dataset. |
| `crop_species` | String | e.g. `Coffee`, `Pepper`, `Rice`, `Tomato`, `Corn`, `Chili`, `Durian` | **Yes** | Non-empty. Must match target botanical taxonomy. |
| `disease_label` | String | Standard diagnosis label, e.g. `Healthy`, `Leaf_Rust`, `Bacterial_Spot` | **Yes** | Non-empty. Corresponds to model class names. |
| `disease_label_vi` | String | Vietnamese translation, e.g. `Khỏe mạnh`, `Bệnh gỉ sắt` | **Yes** | Localized agronomic term for extension services. |
| `disease_status` | Enum | `Healthy`, `Confirmed_Disease`, `Unknown`, `Multiple_Conditions`, `Uncertain` | **Yes** | Explicit state. Unknown or Uncertain cannot be converted into a disease guess. |
| `label_quality` | Enum | `Level_A`, `Level_B`, `Level_C` | **Yes** | Determines inclusion in primary accuracy reporting. |
| `ground_truth_source` | String | e.g. `Lab_PCR`, `Pathologist_Consensus`, `Agronomist_Visual`, `Farmer_Self_Report` | **Yes** | Scientific attribution of diagnosis. |
| `verification_status` | Enum | `Verified`, `Tentative`, `Unverified` | **Yes** | Level_A requires `Verified`. Level_B requires `Tentative` or `Verified`. |
| `collection_location_id` | String | e.g. `VN_DLK_01` (Dak Lak Farm 01) | **Yes** | Used to prevent geographic data leakage across splits. |
| `collection_session_id` | String | e.g. `SES_20261120_01` | **Yes** | Used to prevent intra-session temporal leakage. |
| `capture_date` | String | `^\d{4}-\d{2}-\d{2}$` | **Yes** | ISO-8601 calendar date. |
| `lighting_condition` | Enum | `Direct_Sunlight`, `Overcast_Diffused`, `Shade`, `Golden_Hour`, `Artificial_Indoor`, `Backlit` | **Yes** | Environmental slice metadata. |
| `background_condition` | Enum | `Complex_Soil_Weeds`, `In_Situ_Foliage`, `Hand_Held`, `White_Board`, `Plain_Backdrop` | **Yes** | Environmental slice metadata. |
| `camera_device` | String | e.g. `iPhone_13`, `Galaxy_S22`, `Sony_A7` | **Yes** | Hardware specification. |
| `image_quality` | Enum | `High`, `Medium`, `Low_Blur`, `Under_Over_Exposed` | **Yes** | Quality slice metadata. |
| `leaf_visibility` | Enum | `Single_Clean_Leaf`, `Partially_Occluded`, `Clustered_Canopy`, `Extreme_Close_Up` | **Yes** | Occlusion slice metadata. |
| `consent_status` | Enum | `Consented_Public_Research`, `Farm_Owner_Permitted`, `Proprietary_Restricted` | **Yes** | Legal compliance and data sharing authorization. |
| `split` | Enum | `Development`, `Validation`, `Blind_Test` | **Yes** | Strict partition assignment. |
| `file_path` | String | Relative or absolute path to image file | Optional | Resolved during evaluation. |
| `sha256_hash` | String | `^[a-fA-F0-9]{64}$` | Optional | Byte-level file checksum to detect duplicates. |
| `specimen_id` | String | e.g. `TREE_COFFEE_ROW12_04` | Optional | Individual plant identifier for longitudinal tracking. |
| `annotation_notes` | String | Free text | Optional | Pathologist notes or symptom descriptions. |

---

## 3. Label Quality Hierarchy (Level A, B, C)

To prevent unverified field data from corrupting statistical accuracy reports, labels are strictly stratified:

### Level A — Authoritative Ground Truth (Primary Scientific Benchmark)
* **Criteria:** Verified via laboratory diagnostic assay (e.g., Polymerase Chain Reaction - PCR, ELISA, microscopic spore culturing) **OR** independent consensus confirmation by $\ge 2$ certified plant pathologists.
* **Usage:** **Mandatory** for all official benchmark accuracy, F1-score, and calibration reports.
* **Constraint:** Must have `verification_status: "Verified"` and cannot have `disease_status: "Unknown"` or `"Uncertain"`.

### Level B — Extension / Field Professional Ground Truth (Secondary Benchmark)
* **Criteria:** Visual diagnosis conducted in the field by an agricultural extension officer, agronomist, or qualified crop consultant, accompanied by reference symptom documentation, without laboratory culturing.
* **Usage:** Reported in auxiliary field monitoring tables; strictly segregated from Level A accuracy metrics.

### Level C — Unverified Self-Report (Exploratory / Non-Benchmark)
* **Criteria:** Data submitted by farmers or mobile app users without formal verification.
* **Usage:** Ingestion tracking and distribution analysis only. **Zero weight** in model accuracy validation.

---

## 4. Disease Status Integrity Rules

1. **Handling Unknown Conditions:** If symptoms cannot be definitively diagnosed, the record must be marked `disease_status: "Unknown"`. It is scientifically unacceptable to force an unknown specimen into a model class guess.
2. **Multiple Conditions:** When foliage presents co-infections (e.g. Cercospora co-occurring with Leaf Rust), the status is `disease_status: "Multiple_Conditions"`, and notes must list all co-occurring pathologies.
3. **Uncertain Diagnoses:** Early symptom stages that mimic nutritional chlorosis must be labeled `disease_status: "Uncertain"`.
