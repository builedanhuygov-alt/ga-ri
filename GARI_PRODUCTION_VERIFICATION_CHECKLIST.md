# GARI — PRODUCTION VERIFICATION & DEPLOYMENT CHECKLIST

**Document ID:** GARI-CHECKLIST-PROD-005  
**Production Host:** Vercel (`https://gari-team.vercel.app`)  
**Deployment Policy:** READ-ONLY AUDIT PERFORMED. DEPLOYMENT ON HOLD PENDING USER EXECUTION.  
**Author:** Senior Full-stack, React & Production Reliability Engineer  

---

## 1. READ-ONLY PRODUCTION BASELINE AUDIT

Prior to any deployment, public endpoints were queried in read-only mode to capture production reality:

| Public Endpoint | Method | Status | Response / Behavior | Analysis |
| :--- | :---: | :---: | :--- | :--- |
| `https://gari-team.vercel.app/predict` | GET | `HTTP 200 OK` | HTML document returned (`ETag: "d04d1e3f8ed473142883f73e00130aa5"`). | Unpatched frontend from 19 Nov 2026. Lacks button state synchronization. |
| `https://gari-team.vercel.app/api/health` | GET | `HTTP 200 OK` | `{"status":"healthy","service":"GARI Independent Auth Server",...}` | Independent auth server is operational on Vercel serverless. |
| `https://gari-team.vercel.app/api/user/quota` | GET | `HTTP 503` | `{"success":false,"code":"QUOTA_SERVICE_UNAVAILABLE",...}` | Expected: Worker laptop is in standby; proxy cleanly returns 503. |
| `https://gari-team.vercel.app/api/plant/diagnose` | POST | `HTTP 503` | `{"success":false,"code":"AI_INFERENCE_STANDBY",...}` | Expected: Worker laptop is in standby; proxy cleanly returns 503 standby notice. |

---

## 2. PRE-DEPLOYMENT VERIFICATION CHECKLIST (LOCAL HOST)

Before deploying the local fixes to Vercel, the engineer must verify:

- [x] **Git Workspace Integrity:**
  - Branch: `preview/incident-recovery-2026-11-17`
  - Model weights, checkpoints, and SAMA architectures untouched.
  - Zero uncommitted test fixtures committed to git.
- [x] **Automated Regression Suites Passed:**
  - `scratch/test_quota_and_diagnosis_e2e.py`: 23/23 Playwright tests passed.
  - `scratch/test_proxy_suite.js`: 19/19 Proxy tests passed.
  - `tests/test_diagnosis_pipeline_e2e.py`: 4/4 suites passed.
  - `tests/test_module_11_subscription_usage.py`: 10/10 tests passed.
  - `tests/test_leaf_validation_pipeline.py`: 6/6 tests passed.
  - `tests/test_consolidation_and_rbac.py`: 13/13 tests passed.
- [x] **Client-Side Decoupling Verified:**
  - Quota failure does **not** permanently disable the diagnosis button.
  - Valid image selection enables `#btnPredict`.
  - Empty image selection disables `#btnPredict`.
  - Bounded timeouts (8s for quota, 45s for diagnosis) prevent frozen UI.
- [x] **Proxy Hardening Verified:**
  - `readRawBody()` edge case for empty or mock bodies resolved.
  - 10 MB payload limits and 413 handling verified.

---

## 3. PRODUCTION DEPLOYMENT PROCEDURE (FOR AUTHORIZED OPERATOR)

> [!IMPORTANT]
> The automated assistant has strictly adhered to the constraint **NOT to deploy to Vercel, NOT to modify Vercel environment variables, and NOT to commit or push to Git**. The following steps are to be executed manually by the project owner.

### Step 1: Review Local Changes
Review the staged fixes:
```powershell
git diff api/[...path].js frontend2/predict.html frontend2/localization.js
```

### Step 2: Commit Remediations
```powershell
git add api/[...path].js frontend2/api/[...path].js frontend2/predict.html frontend2/.vercel/output/static/predict.html frontend2/localization.js
git commit -m "fix(prod): synchronize diagnosis button state and decouple quota fetch failure"
```

### Step 3: Start Local Worker & Cloudflare Tunnel
On the host laptop:
```powershell
.\START_GARI.bat
```
Confirm the output URL in `logs/gari_tunnel_url.txt` (e.g. `https://xxxx.trycloudflare.com`).

### Step 4: Configure Vercel Backend URL
In the Vercel Dashboard:
1. Navigate to **Project Settings** $\rightarrow$ **Environment Variables**.
2. Set `VERCEL_BACKEND_API_URL` to the active tunnel URL from Step 3.
3. Save changes for the `Production` and `Preview` environments.

### Step 5: Deploy to Vercel Production
Using the Vercel CLI (or Git trigger):
```powershell
vercel --prod
```

---

## 4. POST-DEPLOYMENT E2E VERIFICATION (MANUAL TEST SCRIPT)

Once deployed, perform the following manual test protocol on `https://gari-team.vercel.app/predict`:

### Test 1: Worker Standby UX (When Laptop is Off)
1. Stop the worker (`STOP_GARI.bat`).
2. Open `https://gari-team.vercel.app/predict` in a fresh Incognito browser window.
3. Observe Quota Badge:
   - Should display: `⚠️ Không thể tải lượt phân loại`
   - Subtext should display: `Lỗi kết nối máy chủ hạn ngạch.` with a `Thử lại` button.
4. Select a valid leaf image (`scratch/test_leaf_sample.jpg`).
5. **Verify Button State:** `#btnPredict` (`Tiến hành kiểm tra lá`) **MUST BE ENABLED** (green, clickable).
6. Click `Tiến hành kiểm tra lá`.
7. **Verify Standby Response:**
   - The UI shows `Đang xử lý...`.
   - The UI transitions gracefully to the standby message:
     `"Máy chủ chẩn đoán AI nông nghiệp hiện đang trong trạng thái chờ hoặc đang nâng cấp mô hình. Vui lòng thử lại sau giây lát."`
   - The selected image remains in the preview box (not wiped).
   - The button resets to `Tiến hành kiểm tra lá` and remains clickable.

### Test 2: Worker Active Diagnosis Flow (When Laptop is On)
1. Start the worker (`START_GARI.bat`).
2. Click `Thử lại` on the quota badge.
3. Observe Quota Badge: Updates to `Đã dùng X/5 lượt (Y còn lại)`.
4. Select a valid leaf image.
5. Click `Tiến hành kiểm tra lá`.
6. **Verify Result:**
   - Pipeline stages 1 $\rightarrow$ 2 $\rightarrow$ 3 $\rightarrow$ 4 complete smoothly.
   - Result card renders with crop name (e.g. `Cà chua`), disease name (e.g. `Bệnh mốc sương`), and confidence percentage.
   - Quota counter decrements by 1.

### Test 3: Non-Leaf Image Rejection
1. Select a synthetic non-leaf image (e.g. solid blue card or non-plant item).
2. Click `Tiến hành kiểm tra lá`.
3. **Verify Gate:**
   - Pre-inference gate rejects image with status `NOT_A_LEAF`.
   - Clear Vietnamese advisory displayed: `"Ảnh chụp không phải là lá cây hoặc độ sắc nét chưa đạt."`.
   - Quota is **not** decremented.

---

## 5. EMERGENCY ROLLBACK PLAN

If unexpected regressions occur following production deployment:

1. **Instant Vercel Instant Rollback:**
   In Vercel Dashboard $\rightarrow$ **Deployments** $\rightarrow$ select the previous deployment (`19 Nov 2026 07:17:54 GMT`) $\rightarrow$ Click **Instant Rollback**.
2. **Local Git Rollback:**
   ```powershell
   git revert HEAD
   git push origin preview/incident-recovery-2026-11-17
   ```
3. **Standby Safety Guarantee:**
   Because all quota authorization and model validation occur server-side in `api_server.py`, the rollback poses zero data-loss risk to historical diagnosis records in SQLite.
