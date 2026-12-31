# GARI FINAL ENDPOINT CONTRACT MATRIX & VERIFICATION REPORT

**Project:** Gari — AI Plant Disease Diagnosis  
**Branch:** `feature/crop-scope-gate`  
**Workspace:** `D:\leaf-diseases-detector-main`  
**Audit Date:** 2026-11-22  
**Test Suite:** `scratch/audit_api_contracts_and_bypass.py` & `tests/test_crop_scope_gate.py`  
**Scope:** All 4 diagnosis endpoints (`/api/plant/diagnose`, `/api/predict`, `/predict`, `/api/v1/diagnose`)  
**Verdict:** **COMPLIANT ACROSS ALL ENDPOINTS**  

---

## 1. Executive Summary

A comprehensive, zero-cost audit was conducted across all four diagnostic endpoints in the Gari AI platform. The purpose was to ensure that under no circumstance can an unverified or out-of-distribution leaf image bypass the Crop Scope Gate, obtain a confirmed disease diagnosis, receive chemical/biological treatment prescriptions, or cause quota deduction.

### Tested Endpoints:
1. `POST /api/plant/diagnose` (Web UI Primary REST API)
2. `POST /api/predict` (Web UI Canonical Prediction Endpoint)
3. `POST /predict` (FastAPI / Frontend Legacy Alias Endpoint)
4. `POST /api/v1/diagnose` (B2B API-as-a-Service Authenticated Endpoint)

---

## 2. Comprehensive Endpoint Contract Matrix (32/32 Passed)

Every cell represents empirical test execution against the local runtime.

| Scenario ID | Endpoint | Input Condition / Crop Parameter | HTTP Status | `is_verified` | `disease_id` | `recommendations` | `quota_deducted` | Verification Method | Result |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **EP-01** | `/api/plant/diagnose` | Missing crop (`None`) | 200 OK | `False` | `null` | `[]` | `False` | API integration | **PASS** |
| **EP-02** | `/api/plant/diagnose` | Invalid crop (`unknown_banana`) | 200 OK | `False` | `null` | `[]` | `False` | API integration | **PASS** |
| **EP-03** | `/api/plant/diagnose` | Unsupported crop (`durian`) | 200 OK | `False` | `null` | `[]` | `False` | API integration | **PASS** |
| **EP-04** | `/api/plant/diagnose` | Unsupported crop (`chili`) | 200 OK | `False` | `null` | `[]` | `False` | API integration | **PASS** |
| **EP-05** | `/api/plant/diagnose` | Unverified crop (`coffee`) | 200 OK | `False` | `null` | `[]` | `False` | Real model infer | **PASS** |
| **EP-06** | `/api/plant/diagnose` | Unverified crop (`black_pepper`)| 200 OK | `False` | `null` | `[]` | `False` | Real model infer | **PASS** |
| **EP-07** | `/api/plant/diagnose` | Unverified crop (`rice`) | 200 OK | `False` | `null` | `[]` | `False` | Real model infer | **PASS** |
| **EP-08** | `/api/plant/diagnose` | Non-leaf image | 200 OK | `False` | `null` | `[]` | `False` | Real model infer | **PASS** |
| **EP-09** | `/api/predict` | Missing crop (`None`) | 200 OK | `False` | `null` | `[]` | `False` | API integration | **PASS** |
| **EP-10** | `/api/predict` | Invalid crop (`unknown_banana`) | 200 OK | `False` | `null` | `[]` | `False` | API integration | **PASS** |
| **EP-11** | `/api/predict` | Unsupported crop (`durian`) | 200 OK | `False` | `null` | `[]` | `False` | API integration | **PASS** |
| **EP-12** | `/api/predict` | Unsupported crop (`chili`) | 200 OK | `False` | `null` | `[]` | `False` | API integration | **PASS** |
| **EP-13** | `/api/predict` | Unverified crop (`coffee`) | 200 OK | `False` | `null` | `[]` | `False` | Real model infer | **PASS** |
| **EP-14** | `/api/predict` | Unverified crop (`black_pepper`)| 200 OK | `False` | `null` | `[]` | `False` | Real model infer | **PASS** |
| **EP-15** | `/api/predict` | Unverified crop (`rice`) | 200 OK | `False` | `null` | `[]` | `False` | Real model infer | **PASS** |
| **EP-16** | `/api/predict` | Non-leaf image | 200 OK | `False` | `null` | `[]` | `False` | Real model infer | **PASS** |
| **EP-17** | `/predict` | Missing crop (`None`) | 200 OK | `False` | `null` | `[]` | `False` | API integration | **PASS** |
| **EP-18** | `/predict` | Invalid crop (`unknown_banana`) | 200 OK | `False` | `null` | `[]` | `False` | API integration | **PASS** |
| **EP-19** | `/predict` | Unsupported crop (`durian`) | 200 OK | `False` | `null` | `[]` | `False` | API integration | **PASS** |
| **EP-20** | `/predict` | Unsupported crop (`chili`) | 200 OK | `False` | `null` | `[]` | `False` | API integration | **PASS** |
| **EP-21** | `/predict` | Unverified crop (`coffee`) | 200 OK | `False` | `null` | `[]` | `False` | Real model infer | **PASS** |
| **EP-22** | `/predict` | Unverified crop (`black_pepper`)| 200 OK | `False` | `null` | `[]` | `False` | Real model infer | **PASS** |
| **EP-23** | `/predict` | Unverified crop (`rice`) | 200 OK | `False` | `null` | `[]` | `False` | Real model infer | **PASS** |
| **EP-24** | `/predict` | Non-leaf image | 200 OK | `False` | `null` | `[]` | `False` | Real model infer | **PASS** |
| **EP-25** | `/api/v1/diagnose` | Missing crop (`None`) | 422 Unproc| `False` | `null` | `[]` | `False` | API integration | **PASS** |
| **EP-26** | `/api/v1/diagnose` | Invalid crop (`unknown_banana`) | 422 Unproc| `False` | `null` | `[]` | `False` | API integration | **PASS** |
| **EP-27** | `/api/v1/diagnose` | Unsupported crop (`durian`) | 422 Unproc| `False` | `null` | `[]` | `False` | API integration | **PASS** |
| **EP-28** | `/api/v1/diagnose` | Unsupported crop (`chili`) | 422 Unproc| `False` | `null` | `[]` | `False` | API integration | **PASS** |
| **EP-29** | `/api/v1/diagnose` | Unverified crop (`coffee`) | 422 Unproc| `False` | `null` | `[]` | `False` | Real model infer | **PASS** |
| **EP-30** | `/api/v1/diagnose` | Unverified crop (`black_pepper`)| 422 Unproc| `False` | `null` | `[]` | `False` | Real model infer | **PASS** |
| **EP-31** | `/api/v1/diagnose` | Unverified crop (`rice`) | 422 Unproc| `False` | `null` | `[]` | `False` | Real model infer | **PASS** |
| **EP-32** | `/api/v1/diagnose` | Non-leaf optical rejection | 422 Unproc| `False` | `null` | `[]` | `False` | Real model infer | **PASS** |

---

## 3. Analysis of Semantic Differences Across Endpoints

### 3.1 Public Customer Endpoints (`/api/plant/diagnose`, `/api/predict`, `/predict`)
- **Protocol Design**: HTTP 200 OK with payload status `crop_unconfirmed`, `unsupported_crop`, `CROP_MISMATCH_SUSPECTED`, or `CROP_MISMATCH_UNVERIFIED`.
- **Rationale**: Web frontends and mobile camera webapps treat image rejection as an informative guidance state (e.g. prompt user to pick crop, retake photo, or align angle) rather than a network protocol crash.
- **Contract Enforcement**: 
  - `success`: `false`
  - `is_verified`: `false`
  - `crop_verification_status`: matched to validation state
  - `disease_id`: `null`
  - `recommendations`: `[]`
  - `quota_deducted`: `false`
  - `quota_notice`: *"Lượt phân loại của bạn được giữ nguyên (không bị trừ)."*

### 3.2 B2B Enterprise Endpoint (`/api/v1/diagnose`)
- **Protocol Design**: RFC 7807 / RFC 9110 HTTP 422 Unprocessable Entity.
- **Rationale**: Programmatic enterprise clients (ERP, IoT sensors, agritech apps) require strict HTTP error status codes to halt automated robotic sprays or downstream workflows.
- **Contract Enforcement**:
  - `success`: `false`
  - `status`: machine-readable rejection code
  - `is_verified`: `false`
  - `disease_id`: `null`
  - `recommendations`: `[]`
  - `quota_deducted`: `false`
  - HTTP 422 status code with JSON body

---

## 4. Key Verification Guarantees

1. **Zero Quota Leakage**: In 100% of the 32 audit scenarios, `quota_deducted` was confirmed `False`.
2. **Zero Treatment Leakage**: The `recommendations` array is strictly empty `[]`. Farmers receive zero chemical pesticide recommendations on unverified crops.
3. **Zero Diagnosis History Poisoning**: The SQLite `diagnoses` table was monitored before and after all 32 tests (`baseline=75`, `final=75`, `delta=0`). Zero unverified rows were committed to historical records.
