# GARI — "TIẾN HÀNH KIỂM TRA LÁ" DIAGNOSIS BUTTON LIFECYCLE TRACE

**Document ID:** GARI-TRACE-DIAGNOSE-002  
**Target Component:** `#btnPredict` (`Tiến hành kiểm tra lá`) in `frontend2/predict.html`  
**Author:** Senior Full-stack, React & Reliability Engineering  

---

## 1. COMPONENT & DOM ANATOMY

In `frontend2/predict.html`, the diagnosis action is defined as:

```html
<button type="button" class="btn btn-primary btn-block btn-lg" id="btnPredict" disabled>
    <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
        <polygon points="5 3 19 12 5 21 5 3"/>
    </svg> 
    Tiến hành kiểm tra lá
</button>
```

---

## 2. STEP-BY-STEP LIFECYCLE ANALYSIS

### 2.1 Image Selection State
- User selects an image either via drag-and-drop onto `#dropzone` or via `#fileInput` file picker.
- Upon selection, the file is validated (`isValidImageFile(file)` checking MIME types and magic bytes) and stored in `window.selectedFile`.
- The UI mounts the image preview inside `#previewImg` and exposes `#btnRemoveImg`.

### 2.2 Image Validation Gate (Client & Server)
- **Client Side:** Preflight checks file size ($\le 10$ MB), valid image MIME types (`image/jpeg`, `image/png`, `image/webp`), and dimensions.
- **Server Side:** Authoritative pre-inference gate evaluates optical clarity (Laplacian variance $> 15.0$, brightness $15 \le \mu \le 240$) and botanical pigments (Excess Green Index $\text{ExG} > -15.0$).

### 2.3 Crop Selection State
- Optional crop selector (`#cropSelect`). If set to `auto` or empty, the backend uses its SAMA ViT global crop classifier (`Model tong`) to determine the crop automatically.

### 2.4 Diagnosis Button Disabled Conditions (Before vs. After Fix)

| Condition | Deployed Production (Before) | Remediated Workspace (After) |
| :--- | :--- | :--- |
| **Initial page load** | `disabled` was omitted in static HTML, but set to `true` if quota failed. | `disabled` is set in static HTML; updated by `updatePredictButtonState()`. |
| **No image selected** | Button remained enabled or disabled arbitrarily based on quota error. | **Strictly disabled** with tooltip: `"Vui lòng chọn hoặc chụp ảnh một chiếc lá cây trước khi chẩn đoán"`. |
| **Valid image selected** | **BUG:** If quota had failed on startup, `fileInput.onchange` never re-enabled `btnPredict`. | **Enabled immediately** (`btn.disabled = false`). |
| **Image removed** | Left in ambiguous state. | **Strictly re-disabled**. |
| **In-flight diagnosis** | Disabled with text `"Đang xử lý..."`. | Disabled with text `"Đang xử lý..."` and status dot indicator. |
| **Quota exhausted (`rem <= 0`)** | Disabled with exhaustion warning. | Disabled with exhaustion warning. |
| **Quota network failure (503/offline)** | **BUG:** Permanently disabled `btnPredict` with message `"Vui lòng bấm Thử lại..."`. | **Remains ENABLED with valid image**. Server performs authoritative quota authorization. |

### 2.5 Click Handler Binding
- Bound in `initPredictPage()`:
  ```javascript
  document.getElementById('btnPredict').onclick = () => runInference();
  ```
- **Why clicking the button previously did not start diagnosis:**
  1. The HTML DOM element retained `disabled="true"`. Under the HTML specification, browsers discard mouse click events on disabled `<button>` elements.
  2. Even if a user manually removed the `disabled` attribute in DevTools, `runInference()` contained two early `return` gates:
     - `if (!currentQuotaData) { toast('Chưa tải được thông tin hạn ngạch...'); return; }`
     - `if (!activeUser) { toast('Vui lòng đăng nhập...'); return; }`
  3. These gates completely aborted the request before `fetch()` could even be called.

### 2.6 Form Submission & Duplicate Guard
- Button is explicitly `type="button"` inside a non-submitting container to prevent full-page browser reload.
- Duplicate submission guard:
  ```javascript
  const requestId = ++diagnosisRequest.requestId;
  diagnosisRequest.status = 'processing';
  btn.disabled = true;
  btn.innerHTML = '<span class="status-dot"></span> Đang xử lý...';
  ```
  Verified in automated Test 10: rapidly clicking multiple times dispatches exactly 1 network request.

### 2.7 Loading State Transitions & Animations
1. Button changes to `<span class="status-dot"></span> Đang xử lý...`.
2. Diagnosis progress stages render in `#diagnosisPipeline`:
   - Stage 1: Kiểm tra chất lượng & độ nét lá cây.
   - Stage 2: Nhận diện loài cây trồng.
   - Stage 3: Phân tích bệnh học nông nghiệp.
   - Stage 4: Tạo khuyến nghị xử lý & phác đồ.
3. Loading state is strictly reset in a `finally` block:
   ```javascript
   finally {
       diagnosisRequest.status = 'idle';
       btn.innerHTML = '<svg .../> Tiến hành kiểm tra lá';
       updatePredictButtonState();
   }
   ```

### 2.8 API Request Construction
- **URL:** `/api/plant/diagnose`
- **Method:** `POST`
- **Body:** `FormData` containing:
  - `file`: Selected binary blob.
  - `crop_hint`: Selected crop or `""`.
  - `include_boxes`: `"false"`.
  - `request_id`: Client UUID for idempotency.
- **Headers:** Auth headers (`Authorization: Bearer ...` if logged in, or automatic guest cookies).

### 2.9 API Response Parsing & Standby Handling
When the worker is offline, the Vercel proxy returns `HTTP 503` with `code: "AI_INFERENCE_STANDBY"`:
- The UI handles `AI_INFERENCE_STANDBY` cleanly:
  - Renders a prominent standby notice in Vietnamese:
    `"Máy chủ chẩn đoán AI nông nghiệp hiện đang trong trạng thái chờ hoặc đang nâng cấp mô hình. Vui lòng bấm thử lại sau giây lát."`
  - Does **NOT** fabricate model results.
  - Does **NOT** display fake predictions.
  - Does **NOT** pretend diagnosis succeeded.
- The selected leaf image is **preserved** in the UI, allowing the user to click again once the worker starts.

---

## 3. AUDIT OF SUSPECTED FAILURE MODES

| Suspected Failure Mode | Found in Code? | Resolution |
| :--- | :---: | :--- |
| JavaScript runtime syntax exception | No | Verified clean execution in Chrome V8 via Playwright. |
| Missing event listener | Yes | `fileInput.onchange` lacked button re-enable synchronization. Fixed. |
| Permanently stuck loading state | No | Protected by 45-second bounded timer and `finally` reset. |
| Silent catch block | Yes | `catch (err)` swallowed errors without actionable feedback. Replaced with clear Vietnamese error banners. |
| Quota state blocking diagnosis | Yes | `if (!currentQuotaData)` blocked execution. Removed. |
| Guest authentication blocking diagnosis | Yes | `if (!activeUser)` blocked guests. Removed. |

---

## 4. VERIFICATION PROOF

- **Automated Test 7 (Enabled with valid image):** **PASS**
- **Automated Test 8 (Disabled without image):** **PASS**
- **Automated Test 9 (Click dispatches request):** **PASS** (Request count: 1)
- **Automated Test 10 (Duplicate guard):** **PASS** (Button remains disabled during processing)
- **Automated Test 11 (Successful diagnosis display):** **PASS**
- **Automated Test 13.2 (Button enabled despite quota offline):** **PASS**
- **Automated Test 13.3 (Loading state reset in finally):** **PASS**
- **Automated Test 13.4 (Image preserved after network error):** **PASS**
