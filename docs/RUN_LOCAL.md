# Running GARI 3.0 Locally (`docs/RUN_LOCAL.md`)

## Prerequisites
- Python 3.11+ (tested on Python 3.14.0 on Windows 11, 16 GB RAM)
- Dependencies: `pip install -r requirements-production.txt` (includes `fastapi`, `uvicorn`, `torch`, `timm`, `onnxruntime`, `safetensors`, `pillow`, `bcrypt`, `PyJWT`, `psutil`)

## Startup Commands (Windows PowerShell)
```powershell
cd D:\leaf-diseases-detector-main
$env:APP_ENV = "development"
python -m uvicorn api_server:app --host 127.0.0.1 --port 8000
```

## Verification URLs
- Dashboard: `http://127.0.0.1:8000/`
- GARI Vision Diagnosis: `http://127.0.0.1:8000/predict`
- Login / Register: `http://127.0.0.1:8000/login`, `http://127.0.0.1:8000/register`
- Farms: `http://127.0.0.1:8000/farms`
- Health & Readiness: `http://127.0.0.1:8000/health`, `http://127.0.0.1:8000/ready`
- OpenAPI Docs (non-prod): `http://127.0.0.1:8000/docs`

## Running Automated Tests
```powershell
python -m pytest tests/test_gari_3_0_hardening.py tests/test_crop_scope_gate.py tests/test_quota_atomic_consume.py -v
```

## Model Inventory & Evaluation
```powershell
python tools/evaluate_models.py --benchmark-sample tests/fixtures/test_leaf.jpg --models Coffee,Tomato,Rice,Black_Pepper,Maize --limit 5
```
