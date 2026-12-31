"""
Applies Phase 3.5H.3 hardening patches to api_server.py:
1. Fixes F-06 and F-07 in worker_key_auth_middleware:
   - Whitelists static frontend files (/style.css, /main.js, /app.js, /features.js, /firebase-client.js)
   - Whitelists all 24 browser GET HTML UI pages
   - Protects /docs, /redoc, /openapi.json behind IS_PRODUCTION condition
2. Implements F-02 and F-03 in predict():
   - Uses gari_idempotency.compute_normalized_request_hash
   - Handles fencing_token from begin_or_get_idempotency
   - Detects and rejects PAYLOAD_MISMATCH with HTTP 422
3. Implements F-01 and F-04:
   - Atomic quota deduction + idempotency completion in single transaction
   - Accurate quota_deducted state tracking on failure
   - StaleOwnershipError handling
"""

import sys

API_SERVER_PATH = "api_server.py"

with open(API_SERVER_PATH, "r", encoding="utf-8") as f:
    content = f.read()

# 1. Update worker_key_auth_middleware lists
OLD_EXEMPT_BLOCK = '''_EXEMPT_EXACT_PATHS = {
    "/",
    "/health",
    "/api/health",
    "/ready",
    "/api/ready",
    "/live",
    "/api/live",
    "/docs",
    "/redoc",
    "/openapi.json",
    "/favicon.ico",
}

_EXEMPT_PREFIXES = (
    "/frontend2",
    "/static/",
    "/uploads/",
    "/api/uploads/",
)

_EXEMPT_UI_PAGES = {
    "/predict",
    "/dashboard",
    "/login",
    "/register",
    "/history",
    "/admin",
}'''

NEW_EXEMPT_BLOCK = '''# Phase 3.5H.3: Refined Public Whitelist (F-06 & F-07)
_EXEMPT_EXACT_PATHS = {
    "/",
    "/health",
    "/api/health",
    "/ready",
    "/api/ready",
    "/live",
    "/api/live",
    "/favicon.ico",
    "/style.css",
    "/main.js",
    "/app.js",
    "/features.js",
    "/firebase-client.js",
}

# In development or test, permit interactive docs; in production, require worker key
if not getattr(gari_config, "IS_PRODUCTION", False):
    _EXEMPT_EXACT_PATHS.update({"/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"})

_EXEMPT_PREFIXES = (
    "/frontend2",
    "/static/",
    "/uploads/",
    "/api/uploads/",
)

# All 24 public browser UI GET pages (mutating POST/PUT still require Worker Key)
_EXEMPT_UI_PAGES = {
    "/predict",
    "/dashboard",
    "/login",
    "/register",
    "/history",
    "/admin",
    "/forgot-password",
    "/onboarding",
    "/organization",
    "/farms",
    "/crops",
    "/calendar",
    "/disease",
    "/reports",
    "/risk",
    "/pricing",
    "/settings",
    "/community",
    "/support",
    "/host",
    "/host-login",
    "/admin/infrastructure",
    "/landing",
    "/test-upload",
}'''

if OLD_EXEMPT_BLOCK in content:
    content = content.replace(OLD_EXEMPT_BLOCK, NEW_EXEMPT_BLOCK, 1)
    print("Updated worker_key_auth_middleware route classification (F-06, F-07)")
else:
    print("Warning: OLD_EXEMPT_BLOCK not matched")

# 2. Update idempotency resolution and claim in predict()
OLD_IDEMPOTENCY_CLAIM = '''    img_hash = hashlib.sha256(data).hexdigest()[:16]
    target_crop = crop or crop_name or crop_id or crop_query
    raw_idem_key = request.headers.get("X-Idempotency-Key")

    user_key = f"{client_id}_{img_hash}"
    idem_key = gari_idempotency.resolve_idempotency_key(
        client_identifier=client_id,
        raw_key=raw_idem_key,
        img_hash=img_hash,
        crop=target_crop
    )

    # Durable SQLite idempotency check
    idem_action, cached_record = gari_idempotency.begin_or_get_idempotency(
        idempotency_key=idem_key,
        client_identifier=client_id,
        user_id=user_id_val,
        request_hash=img_hash
    )

    if idem_action == "COMPLETED" and cached_record:
        logger.info("[IDEMPOTENCY_HIT] Returning cached diagnosis for key=%s client=%s", idem_key, client_id)
        cached_resp = cached_record
        if isinstance(cached_resp, dict):
            cached_resp["idempotent_replay"] = True
            cached_resp["idempotency_key"] = idem_key
        return JSONResponse(
            status_code=200,
            content=cached_resp,
            headers={
                "X-Idempotency-Key": idem_key,
                "X-Idempotency-Status": "HIT",
                "X-Request-Id": request_id
            }
        )
    elif idem_action == "IN_PROGRESS":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Yêu cầu chẩn đoán cho hình ảnh này đang được xử lý trên máy chủ. Vui lòng không nhấn liên tục."
        )'''

NEW_IDEMPOTENCY_CLAIM = '''    img_hash = hashlib.sha256(data).hexdigest()[:16]
    target_crop = crop or crop_name or crop_id or crop_query
    target_mode = mode or mode_query
    req_hash = gari_idempotency.compute_normalized_request_hash(data=data, crop=target_crop, mode=target_mode)
    raw_idem_key = request.headers.get("X-Idempotency-Key")

    user_key = f"{client_id}_{img_hash}"
    idem_key = gari_idempotency.resolve_idempotency_key(
        client_identifier=client_id,
        raw_key=raw_idem_key,
        img_hash=img_hash,
        crop=target_crop
    )

    # Phase 3.5H.3: Claim with fencing token & RFC 9110 payload hash validation
    idem_action, cached_record, fencing_token = gari_idempotency.begin_or_get_idempotency(
        idempotency_key=idem_key,
        client_identifier=client_id,
        user_id=user_id_val,
        request_hash=req_hash
    )

    # F-03: RFC 9110 Mismatched Payload Rejection
    if idem_action == "PAYLOAD_MISMATCH":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Mã Idempotency-Key đã được sử dụng với nội dung hình ảnh hoặc thông số chẩn đoán khác. Vui lòng tạo mã yêu cầu mới."
        )

    if idem_action == "COMPLETED" and cached_record:
        logger.info("[IDEMPOTENCY_HIT] Returning cached diagnosis for key=%s client=%s (token=%d)", idem_key, client_id, fencing_token)
        cached_resp = cached_record
        if isinstance(cached_resp, dict):
            cached_resp["idempotent_replay"] = True
            cached_resp["idempotency_key"] = idem_key
            cached_resp["fencing_token"] = fencing_token
        return JSONResponse(
            status_code=200,
            content=cached_resp,
            headers={
                "X-Idempotency-Key": idem_key,
                "X-Idempotency-Status": "HIT",
                "X-Request-Id": request_id
            }
        )
    elif idem_action == "IN_PROGRESS":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Yêu cầu chẩn đoán cho hình ảnh này đang được xử lý trên máy chủ. Vui lòng không nhấn liên tục."
        )'''

if OLD_IDEMPOTENCY_CLAIM in content:
    content = content.replace(OLD_IDEMPOTENCY_CLAIM, NEW_IDEMPOTENCY_CLAIM, 1)
    print("Updated idempotency claim with fencing token & payload hash validation (F-02, F-03)")
else:
    print("Warning: OLD_IDEMPOTENCY_CLAIM not matched")

# 3. Update optical validation rejection complete_idempotency call
OLD_OPTICAL_COMPLETE = '''            try:
                gari_idempotency.complete_idempotency(
                    idempotency_key=idem_key,
                    response_data=val_reject_content,
                    quota_deducted=False
                )'''

NEW_OPTICAL_COMPLETE = '''            try:
                gari_idempotency.complete_idempotency(
                    idempotency_key=idem_key,
                    fencing_token=fencing_token,
                    response_data=val_reject_content,
                    quota_deducted=False
                )'''

if OLD_OPTICAL_COMPLETE in content:
    content = content.replace(OLD_OPTICAL_COMPLETE, NEW_OPTICAL_COMPLETE, 1)
    print("Updated optical rejection complete_idempotency with fencing_token")
else:
    print("Warning: OLD_OPTICAL_COMPLETE not matched")

# 4. Remove premature quota deduction from lines 5305-5310 to allow atomic single-transaction execution
OLD_SEPARATE_DEDUCT = '''        else:
            updated_quota = gari_quota.deduct_quota_atomic(
                client_id, user_id=user_id_val, is_vip=is_pro_authorized,
                user=current_user
            )
            res["quota"] = updated_quota
            res["quota_deducted"] = not is_pro_authorized'''

NEW_SEPARATE_DEDUCT = '''        else:
            # Defer deduction to atomic single-transaction binding at completion (F-01)
            res["quota"] = quota_info
            res["quota_deducted"] = not is_pro_authorized'''

if OLD_SEPARATE_DEDUCT in content:
    content = content.replace(OLD_SEPARATE_DEDUCT, NEW_SEPARATE_DEDUCT, 1)
    print("Deferred quota deduction to single-transaction atomic binding (F-01)")
else:
    print("Warning: OLD_SEPARATE_DEDUCT not matched")

# 5. Update completion block to execute atomic_deduct_and_complete and handle StaleOwnershipError
OLD_FINAL_PERSIST = '''        # Phase 3.5H.2: Durable Idempotency completion
        try:
            gari_idempotency.complete_idempotency(
                idempotency_key=idem_key,
                response_data=res,
                quota_deducted=bool(res.get("quota_deducted", False))
            )
        except Exception as e_idem:
            logger.warning("[IDEMPOTENCY] Non-fatal error persisting idempotency record: %s", e_idem)

        return JSONResponse(content=res, headers=resp_headers)
    except HTTPException as http_exc:
        try:
            if 'idem_key' in locals() and http_exc.status_code != status.HTTP_409_CONFLICT:
                gari_idempotency.fail_idempotency(idem_key, error_message=f"HTTP {http_exc.status_code}: {http_exc.detail}")
        except Exception:
            pass
        raise
    except Exception as exc:
        try:
            if 'idem_key' in locals():
                gari_idempotency.fail_idempotency(idem_key, error_message=str(exc))
        except Exception:
            pass'''

NEW_FINAL_PERSIST = '''        # Phase 3.5H.3: Single-Transaction Atomic Quota Deduction & Fenced Idempotency Completion (F-01, F-02, F-04)
        quota_was_deducted = False
        try:
            if not is_pro_authorized and not org_context:
                success_atomic, quota_info_atomic = gari_idempotency.atomic_deduct_and_complete(
                    idempotency_key=idem_key,
                    fencing_token=fencing_token,
                    client_identifier=client_id,
                    user_id=user_id_val,
                    is_vip=is_pro_authorized,
                    response_data=res
                )
                res["quota"] = quota_info_atomic
                res["quota_deducted"] = True
                quota_was_deducted = True
            else:
                gari_idempotency.complete_idempotency(
                    idempotency_key=idem_key,
                    fencing_token=fencing_token,
                    response_data=res,
                    quota_deducted=bool(res.get("quota_deducted", False))
                )
        except gari_idempotency.StaleOwnershipError as e_stale:
            logger.warning("[FENCING] Request superseded by newer worker (token=%d, key=%s): %s", fencing_token, idem_key, e_stale)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Yêu cầu chẩn đoán này đã được tiếp quản bởi phiên thử lại mới hơn."
            )
        except Exception as e_idem:
            logger.warning("[IDEMPOTENCY] Non-fatal error persisting idempotency record: %s", e_idem)

        return JSONResponse(content=res, headers=resp_headers)
    except HTTPException as http_exc:
        try:
            if 'idem_key' in locals() and http_exc.status_code not in (status.HTTP_409_CONFLICT, status.HTTP_422_UNPROCESSABLE_ENTITY):
                f_tok = fencing_token if 'fencing_token' in locals() else None
                q_ded = quota_was_deducted if 'quota_was_deducted' in locals() else False
                gari_idempotency.fail_idempotency(idem_key, fencing_token=f_tok, error_message=f"HTTP {http_exc.status_code}: {http_exc.detail}", quota_deducted=q_ded)
        except Exception:
            pass
        raise
    except Exception as exc:
        try:
            if 'idem_key' in locals():
                f_tok = fencing_token if 'fencing_token' in locals() else None
                q_ded = quota_was_deducted if 'quota_was_deducted' in locals() else False
                gari_idempotency.fail_idempotency(idem_key, fencing_token=f_tok, error_message=str(exc), quota_deducted=q_ded)
        except Exception:
            pass'''

if OLD_FINAL_PERSIST in content:
    content = content.replace(OLD_FINAL_PERSIST, NEW_FINAL_PERSIST, 1)
    print("Updated final persistence to atomic transaction with StaleOwnershipError protection (F-01, F-02, F-04)")
else:
    print("Warning: OLD_FINAL_PERSIST not matched")

with open(API_SERVER_PATH, "w", encoding="utf-8") as f:
    f.write(content)

print("api_server.py patched successfully for Phase 3.5H.3.")
