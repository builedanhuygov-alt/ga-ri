# GARI — FIELD BENCHMARK METRICS FORMULATION & DEFINITION
**Document Reference:** `GARI-METRICS-DEFINITION-V1`  
**Author Authority:** Senior ML Research Engineer & Computer Vision Engineer  
**Code Package Path:** [research/field_benchmark/metrics/](file:///d:/leaf-diseases-detector-main/research/field_benchmark/metrics/)  
**Module References:** `classification.py`, `calibration.py`, `robustness.py`, `selective_risk.py`

---

## 1. Classification Metrics Formulation

Let $\mathcal{D} = \{(x_i, y_i)\}_{i=1}^N$ be the evaluation dataset, where $y_i \in \{1, \dots, K\}$ is the ground truth class label among $K$ distinct classes. Let $\hat{y}_i = \arg\max_{k} \hat{p}_k(x_i)$ denote the Top-1 predicted class, and $\hat{p}(x_i) \in [0, 1]^K$ denote the predicted softmax probability distribution.

### 1.1 Top-1 Accuracy & Top-3 Accuracy
* **Top-1 Accuracy:** The fraction of samples where the highest-scoring class exactly matches ground truth:
  $$\text{Top-1 Accuracy} = \frac{1}{N} \sum_{i=1}^N \mathbb{I}(\hat{y}_i = y_i)$$
* **Top-3 Accuracy:** The fraction of samples where the ground truth label is contained within the model's top 3 candidate predictions:
  $$\text{Top-3 Accuracy} = \frac{1}{N} \sum_{i=1}^N \mathbb{I}(y_i \in \text{Top-3}(\hat{p}(x_i)))$$

### 1.2 Per-Class Precision, Recall, and F1-Score
For each individual class $k \in \{1, \dots, K\}$:
* **True Positives ($TP_k$):** $\sum_{i=1}^N \mathbb{I}(y_i = k \land \hat{y}_i = k)$
* **False Positives ($FP_k$):** $\sum_{i=1}^N \mathbb{I}(y_i \neq k \land \hat{y}_i = k)$
* **False Negatives ($FN_k$):** $\sum_{i=1}^N \mathbb{I}(y_i = k \land \hat{y}_i \neq k)$

$$\text{Precision}_k = \frac{TP_k}{TP_k + FP_k}, \quad \text{Recall}_k = \frac{TP_k}{TP_k + FN_k}$$
$$\text{F1}_k = \frac{2 \cdot \text{Precision}_k \cdot \text{Recall}_k}{\text{Precision}_k + \text{Recall}_k}$$

### 1.3 Macro-F1 vs Weighted-F1 vs Balanced Accuracy
* **Macro-F1 (Primary Metric):** The unweighted arithmetic mean of F1 scores across all classes with support $> 0$:
  $$\text{Macro-F1} = \frac{1}{K_{\text{active}}} \sum_{k=1}^{K_{\text{active}}} \text{F1}_k$$
  *Agronomic Rationale:* Macro-F1 treats rare but economically devastating diseases (e.g. Early Blight or Coffee Rust) with equal importance as common healthy foliage, preventing dominant healthy classes from concealing catastrophic misdiagnoses.
* **Balanced Accuracy:** The unweighted mean of recall across all classes:
  $$\text{Balanced Accuracy} = \frac{1}{K_{\text{active}}} \sum_{k=1}^{K_{\text{active}}} \text{Recall}_k$$
* **Weighted-F1:** F1 scores weighted by class support $N_k$:
  $$\text{Weighted-F1} = \sum_{k=1}^K \frac{N_k}{N} \text{F1}_k$$

---

## 2. Confidence Calibration & Uncertainty Metrics

> [!WARNING]
> Softmax output $\max_k \hat{p}_k(x_i)$ is an uncalibrated activation score, **not a true posterior probability**. Deep neural networks trained with cross-entropy frequently exhibit extreme overconfidence even on completely wrong predictions.

Let $\hat{c}_i = \max_k \hat{p}_k(x_i) \in [0, 1]$ be the model's confidence for sample $i$, and let $a_i = \mathbb{I}(\hat{y}_i = y_i) \in \{0, 1\}$ be the binary correctness.

### 2.1 Expected Calibration Error (ECE)
Samples are partitioned into $M$ equally-spaced confidence bins $B_1, \dots, B_M$ covering the interval $[0, 1]$.
For each bin $B_m$:
$$\text{acc}(B_m) = \frac{1}{|B_m|} \sum_{i \in B_m} a_i, \quad \text{conf}(B_m) = \frac{1}{|B_m|} \sum_{i \in B_m} \hat{c}_i$$
The Expected Calibration Error is the weighted average absolute difference between accuracy and confidence:
$$\text{ECE} = \sum_{m=1}^M \frac{|B_m|}{N} \left| \text{acc}(B_m) - \text{conf}(B_m) \right|$$
*Standard Benchmark Binning:* $M = 10$ uniform bins with boundaries $[0.0, 0.1, 0.2, \dots, 1.0]$.

### 2.2 Brier Score
The Brier Score measures the mean squared error of the predicted confidence against the true binary outcome:
$$\text{Brier} = \frac{1}{N} \sum_{i=1}^N (\hat{c}_i - a_i)^2$$
A lower Brier score represents superior probability calibration.

### 2.3 High-Confidence Error Rate (Critical Diagnostic Hazard)
In agricultural disease diagnosis, false positives delivered with high confidence are dangerous because they prompt farmers to spray costly or toxic chemical fungicides needlessly.
$$\text{High-Confidence Error Rate} = \frac{\sum_{i=1}^N \mathbb{I}(\hat{c}_i \ge \tau_{\text{high}} \land \hat{y}_i \neq y_i)}{\sum_{i=1}^N \mathbb{I}(\hat{c}_i \ge \tau_{\text{high}})}$$
*Standard Benchmark Threshold:* $\tau_{\text{high}} = 0.85$.

---

## 3. Selective Prediction & Abstention Formulation

To safeguard farmers, the system must possess the ability to abstain (reject prediction) when confidence is insufficient.
Given an acceptance confidence threshold $\tau \in [0, 1]$:
* **Coverage $C(\tau)$:** The fraction of samples accepted for diagnosis:
  $$C(\tau) = \frac{1}{N} \sum_{i=1}^N \mathbb{I}(\hat{c}_i \ge \tau)$$
* **Rejection Rate $R_{\text{rej}}(\tau)$:** $1 - C(\tau)$.
* **Selective Risk $R_{\text{sel}}(f, \tau)$:** The error rate among the subset of accepted predictions:
  $$R_{\text{sel}}(f, \tau) = \frac{\sum_{i=1}^N \mathbb{I}(\hat{c}_i \ge \tau \land \hat{y}_i \neq y_i)}{\sum_{i=1}^N \mathbb{I}(\hat{c}_i \ge \tau)}$$
* **Selective Accuracy:** $1 - R_{\text{sel}}(f, \tau)$.

---

## 4. Slice Robustness Formulation

For any metadata slice attribute $S \in \{\text{lighting}, \text{background}, \text{camera}, \text{quality}, \text{visibility}\}$ taking discrete values $v \in \mathcal{V}_S$:
$$\text{Accuracy}(S = v) = \frac{\sum_{i \in \mathcal{D}_v} \mathbb{I}(\hat{y}_i = y_i)}{|\mathcal{D}_v|}, \quad \text{where } \mathcal{D}_v = \{i : S_i = v\}$$
*Robustness Degradation Delta:*
$$\Delta \text{Acc}_S = \max_{v \in \mathcal{V}_S} \text{Accuracy}(S = v) - \min_{v \in \mathcal{V}_S} \text{Accuracy}(S = v)$$
A large $\Delta \text{Acc}_S$ indicates severe environmental vulnerability (e.g. model works under overcast skies but fails in direct sunlight).
