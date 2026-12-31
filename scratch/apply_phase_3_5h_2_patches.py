"""
Applies Phase 3.5H.2 patches to api_server.py:
1. Adds import hmac and import gari_idempotency
2. Adds worker_key_auth_middleware
3. Updates predict() signature and integrates durable idempotency
"""

import sys
import shutil

API_SERVER_PATH = "api_server.py"

with open(API_SERVER_PATH, "r", encoding="utf-8") as f:
    content = f.read()

# 1. Imports
if "import gari_idempotency" not in content:
    assert "import gari_config" in content
    content = content.replace("import gari_config", "import hmac\nimport gari_idempotency\nimport gari_config", 1)
    print("Added imports: hmac, gari_idempotency")

# 2. Worker Key Auth Middleware
WORKER_AUTH_MIDDLEWARE_CODE = '''# Phase 3.5H.2: Worker Authentication Middleware
_EXEMPT_EXACT_PATHS = {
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
}


@app.middleware("http")
async def worker_key_auth_middleware(request: Request, call_next):
    """
    Phase 3.5H.2: Worker Authentication Middleware.
    Validates X-Gari-Worker-Key header on all operational endpoints against
    the server's GARI_WORKER_SECRET_KEY using constant-time comparison.
    Fail-closed: rejects missing or mismatched keys, and rejects if secret unconfigured.
    Exempts public monitoring endpoints and static browser UI assets.
    """
    # 1. Allow CORS preflight requests
    if request.method == "OPTIONS":
        return await call_next(request)

    path = request.url.path

    # 2. Check exemptions
    if path in _EXEMPT_EXACT_PATHS:
        return await call_next(request)

    # UI GET routes are public, but POST/PUT to them (e.g. POST /predict) are protected
    if path in _EXEMPT_UI_PAGES:
        if request.method == "GET":
            return await call_next(request)

    for prefix in _EXEMPT_PREFIXES:
        if path.startswith(prefix):
            return await call_next(request)

    # 3. Fail-closed: Ensure server has GARI_WORKER_SECRET_KEY configured
    expected_key = os.getenv("GARI_WORKER_SECRET_KEY") or getattr(gari_config, "GARI_WORKER_SECRET_KEY", "")
    req_id = getattr(request.state, "request_id", uuid.uuid4().hex[:12])

    if not expected_key:
        logger.error(
            "[%s] Worker authentication failed: GARI_WORKER_SECRET_KEY is not configured on server (path=%s)",
            req_id, path
        )
        return JSONResponse(
            status_code=503,
            content={
                "error": "Worker authentication not configured",
                "detail": "GARI_WORKER_SECRET_KEY is not configured on AI worker.",
                "request_id": req_id
            }
        )

    # 4. Validate header presence
    provided_key = request.headers.get("X-Gari-Worker-Key", "")
    if not provided_key:
        logger.warning(
            "[%s] Worker authentication rejected: missing X-Gari-Worker-Key header (path=%s, client=%s)",
            req_id, path, request.client.host if request.client else "unknown"
        )
        return JSONResponse(
            status_code=401,
            content={
                "error": "Unauthorized worker access",
                "detail": "Missing X-Gari-Worker-Key header.",
                "request_id": req_id
            }
        )

    # 5. Constant-time secret comparison (timing attack prevention)
    if not hmac.compare_digest(provided_key.encode("utf-8"), expected_key.encode("utf-8")):
        logger.warning(
            "[%s] Worker authentication rejected: invalid X-Gari-Worker-Key header (path=%s, client=%s)",
            req_id, path, request.client.host if request.client else "unknown"
        )
        return JSONResponse(
            status_code=401,
            content={
                "error": "Unauthorized worker access",
                "detail": "Invalid X-Gari-Worker-Key header.",
                "request_id": req_id
            }
        )

    return await call_next(request)


'''

if "async def worker_key_auth_middleware" not in content:
    target_timing_middleware = '@app.middleware("http")\nasync def request_correlation_and_timing_middleware'
    assert target_timing_middleware in content, "Could not find request_correlation_and_timing_middleware"
    content = content.replace(target_timing_middleware, WORKER_AUTH_MIDDLEWARE_CODE + target_timing_middleware, 1)
    print("Added worker_key_auth_middleware")

# 3. Update predict() signature: get_current_user -> get_current_user_optional
OLD_SIGNATURE = """    consent_store_image: bool = Form(False),
    save_history: bool = Form(True),
    current_user: Dict[str, Any] = Depends(get_current_user)
):"""

NEW_SIGNATURE = """    consent_store_image: bool = Form(False),
    save_history: bool = Form(True),
    current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional)
):"""

if OLD_SIGNATURE in content:
    content = content.replace(OLD_SIGNATURE, NEW_SIGNATURE, 1)
    print("Updated predict() signature to Depends(get_current_user_optional)")

# 4. Guard moderation call:
OLD_MODERATION = """    # Enforce moderation restrictions (banned, suspended, or upload_restricted)
    gari_moderation.enforce_user_moderation_access(current_user, required_feature=gari_moderation.RESTRICTION_UPLOAD)"""

NEW_MODERATION = """    # Enforce moderation restrictions (banned, suspended, or upload_restricted)
    if current_user:
        gari_moderation.enforce_user_moderation_access(current_user, required_feature=gari_moderation.RESTRICTION_UPLOAD)"""

if OLD_MODERATION in content:
    content = content.replace(OLD_MODERATION, NEW_MODERATION, 1)
    print("Guarded gari_moderation.enforce_user_moderation_access with if current_user:")

# 5. Replace RAM-only _ACTIVE_INFERENCES with durable SQLite idempotency
OLD_INFERENCES_BLOCK = """    # In-flight duplicate inference prevention (double-click protection)
    img_hash = hashlib.sha256(data).hexdigest()[:16]
    user_key = f"{current_user['id']}_{img_hash}"
    async with _ACTIVE_INFERENCES_LOCK:
        now = time.time()
        for k in list(_ACTIVE_INFERENCES.keys()):
            if now - _ACTIVE_INFERENCES[k] > 10.0:
                del _ACTIVE_INFERENCES[k]
        if user_key in _ACTIVE_INFERENCES:
            elapsed = now - _ACTIVE_INFERENCES[user_key]
            if elapsed < 3.0:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Yêu cầu chẩn đoán cho hình ảnh này đang được xử lý trên máy chủ. Vui lòng không nhấn liên tục."
                )
        _ACTIVE_INFERENCES[user_key] = now"""

NEW_INFERENCES_BLOCK = """    # Phase 3.5H.2: Extract client identifier and resolve durable idempotency key
    client_ip = request.client.host if request.client else "127.0.0.1"
    trusted_guest = request.headers.get("X-Gari-Trusted-Guest")
    client_id, user_id_val = gari_quota.get_client_identifier(
        current_user, ip_address=client_ip, trusted_guest_id=trusted_guest
    )
    img_hash = hashlib.sha256(data).hexdigest()[:16]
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
        )"""

if OLD_INFERENCES_BLOCK in content:
    content = content.replace(OLD_INFERENCES_BLOCK, NEW_INFERENCES_BLOCK, 1)
    print("Replaced RAM-only _ACTIVE_INFERENCES with durable SQLite idempotency check")

# 6. Idempotency completion before return JSONResponse(content=res, headers=resp_headers)
OLD_RETURN = """        return JSONResponse(content=res, headers=resp_headers)
    except HTTPException:
        raise
    except Exception as exc:"""

NEW_RETURN = """        # Phase 3.5H.2: Durable Idempotency completion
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
            pass"""

if OLD_RETURN in content:
    content = content.replace(OLD_RETURN, NEW_RETURN, 1)
    print("Added durable idempotency completion and failure handlers")

with open(API_SERVER_PATH, "w", encoding="utf-8") as f:
    f.write(content)

print("api_server.py patched successfully for Phase 3.5H.2.")
