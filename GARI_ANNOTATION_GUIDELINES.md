# GARI — FIELD ANNOTATION GUIDELINES & PATHOLOGY RUBRIC
**Document Reference:** `GARI-ANNOTATION-GUIDELINES-V1`  
**Target Audience:** Plant Pathologists, Certified Agronomists & Data Annotation Reviewers  
**Scientific Objective:** Ensure rigorous, standardized ground truth labeling for agricultural field imagery

---

## 1. Principles of Agronomic Ground-Truthing

Field pathology labeling is inherently more complex than laboratory classification due to abiotic confounding factors, disease progression dynamics, and co-infections. The core principle of Gari annotation is **diagnostic conservatism**:
> *If an image cannot be diagnosed with certainty by a qualified pathologist, it must be designated as `Uncertain` or `Unknown`. Under no circumstances should an annotator infer or guess a disease label based on prior knowledge of what the farmer suspected.*

---

## 2. Step-by-Step Annotation Workflow

```
Image Received
      │
      ▼
[Stage 1: Technical Triage]
├── Check 1: Is foliage clearly visible? (If not -> REJECT)
├── Check 2: Is resolution >= 512x512 with adequate focus? (If not -> Low_Blur)
└── Check 3: Is illumination interpretable? (If black/whiteout -> REJECT)
      │
      ▼
[Stage 2: Botanical Species Identification]
├── Verify target crop: Coffee, Pepper, Rice, Tomato, Chili, Corn, Durian, etc.
└── Ensure background weeds or non-target plants are not mistaken for target crop
      │
      ▼
[Stage 3: Symptom Analysis & Abiotic Differentiation]
├── Step 3.1: Differentiate biotic disease from abiotic stress:
│   ├── Nutrient deficiency (interveinal chlorosis, uniform leaf yellowing)
│   ├── Physical damage (hail, wind scuff, equipment tear)
│   ├── Chemical damage (fertilizer burn, herbicide drift)
│   └── Sunscald / heat necrosis
└── Step 3.2: Pathogen Identification:
    ├── Fungal sporulation / lesion margins / halo zones
    ├── Bacterial water-soaking / angular lesions
    └── Viral mosaic / mottling / leaf curling
      │
      ▼
[Stage 4: Ground Truth Classification & Level Assignment]
├── If supported by lab culture/PCR -> Assign Level_A (Verified)
├── If dual-pathologist consensus confirmed -> Assign Level_A (Verified)
├── If single expert visual identification -> Assign Level_B (Tentative)
└── If farmer unverified claim -> Assign Level_C (Unverified)
      │
      ▼
[Stage 5: Metadata Logging]
└── Record lighting, background, leaf visibility, camera hardware, and notes
```

---

## 3. Pathology Rubric for Priority Crops

### 3.1 Coffee (*Coffea arabica / canephora*)
* **Coffee Leaf Rust (*Hemileia vastatrix*):** Characterized by powdery orange-yellow pustules on the lower (abaxial) leaf surface, with corresponding chlorotic yellow spots on the upper (adaxial) surface.
  * *Confounder Alert:* Do not confuse with Cercospora leaf spot (Brown eye spot) which features dark brown concentric rings with a light gray center.
* **Coffee Berry Disease / Anthracnose (*Colletotrichum kahawae*):** Dark, sunken necrotic lesions on berries and twigs, occasional necrotic marginal leaf blight.
* **Healthy Foliage:** Uniform dark green, glossy lamina, zero sporulating pustules or necrotic patches.

### 3.2 Black Pepper (*Piper nigrum*)
* **Quick Wilt / Foot Rot (*Phytophthora capsici*):** Rapid flaccid wilting of leaves with dark, water-soaked necrotic patches exhibiting irregular, feather-like margins.
* **Anthracnose / Pollu Disease (*Colletotrichum gloeosporioides*):** Circular or irregular brown spots with concentric rings, often leading to shot-hole perforations.
* **Healthy Foliage:** Crisp, heart-shaped dark green leaves without chlorotic mottling or wilt.

### 3.3 Rice (*Oryza sativa*)
* **Rice Blast (*Magnaporthe oryzae*):** Spindle-shaped (elliptical) lesions with brownish margins and gray/white necrotic centers.
* **Bacterial Leaf Blight (*Xanthomonas oryzae*):** Water-soaked stripes starting from leaf tips and margins, expanding into wavy, yellowish-white lesions running along the veins.
* **Brown Spot (*Bipolaris oryzae*):** Oval, dark brown spots resembling sesame seeds, with yellow halo margins.

### 3.4 Tomato & Chili (*Solanaceae*)
* **Early Blight (*Alternaria solani*):** Dark brown, target-board concentric lesions surrounded by a yellow chlorotic margin, typically beginning on older leaves.
* **Late Blight (*Phytophthora infestans*):** Large, irregular water-soaked pale green or dark brown lesions, often with white fungal mildew on the underside during humid mornings.
* **Bacterial Spot (*Xanthomonas spp.*):** Small (2-3 mm), dark, angular or greasy spots on leaves, often surrounded by halos.

---

## 4. Dual-Pathologist Adjudication Protocol

To achieve **Level A** verification without laboratory PCR assays:
1. **Independent Review:** Two certified pathologists examine the image independently without viewing each other's notes or the AI's predictions.
2. **Consensus Requirement:**
   * If both pathologists agree on the exact species and disease label $\rightarrow$ **Level A (Verified)**.
   * If pathologists disagree on the disease label $\rightarrow$ A third senior pathologist acts as tiebreaker. If consensus is still unresolved $\rightarrow$ downgraded to **`Uncertain` (Level B)**.
   * Under no circumstances is a majority vote forced if diagnostic symptoms remain ambiguous.

---

## 5. Image Quality & Environmental Grading Standards

| Parameter | Grade: High | Grade: Medium | Grade: Low / Reject |
| :--- | :--- | :--- | :--- |
| **Focus & Sharpness** | Veins, lesions, and margins sharply resolved at 100% zoom. | Minor motion blur; primary lesion boundary still distinct. | Severe blur; lesion margins unresolvable. **(Reject from Level A)** |
| **Exposure** | Full dynamic range, no blown-out specular highlights. | Slight over/under exposure; pathology features intact. | Completely clipped highlights or solid shadow. **(Reject)** |
| **Occlusion** | Entire target leaf visible, $< 10\%$ covered by other foliage. | $10\text{--}40\%$ covered; diagnostic lesions unobstructed. | $> 50\%$ covered; lesions partially obscured. **(Exclude from Level A)** |
| **Background** | Clean contrast against canopy or soil. | Cluttered background but target leaf clearly distinguishable. | Target leaf blends completely into background weeds. |
