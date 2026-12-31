from pathlib import Path
import re

api_path = Path("api_server.py")
content = api_path.read_text(encoding="utf-8")

# 1. Add imports
import_marker = "import gari_inference_engine\n"
new_imports = """import gari_crop_registry
from gari_crop_registry import (
    CANONICAL_CROPS,
    resolve_canonical_crop,
    STATE_NOT_A_LEAF,
    STATE_IMAGE_QUALITY_LOW,
    STATE_CROP_UNCONFIRMED,
    STATE_UNSUPPORTED_CROP,
    STATE_MODEL_UNAVAILABLE,
    STATE_CROP_MISMATCH_SUSPECTED,
    STATE_DIAGNOSIS_UNCERTAIN,
    STATE_DIAGNOSIS_AVAILABLE,
)
"""
if "import gari_crop_registry" not in content:
    content = content.replace(import_marker, import_marker + new_imports, 1)

# 2. Patch api_v1_diagnose
v1_target_start = "    # 4. Model Routing & VIP check"
v1_target_end = "    # 8. Clean, Secure API Response"

idx_v1_start = content.find(v1_target_start)
idx_v1_end = content.find(v1_target_end)

if idx_v1_start == -1 or idx_v1_end == -1 or idx_v1_start >= idx_v1_end:
    print(f"Error finding api_v1_diagnose targets: start={idx_v1_start}, end={idx_v1_end}")
else:
    v1_replacement = """    # 4. Model Routing & Canonical Crop Scope Gate
    canonical_crop = resolve_canonical_crop(crop)
    if not canonical_crop:
        return JSONResponse(status_code=422, content={
            "success": False,
            "status": "crop_unconfirmed",
            "validation_state": STATE_CROP_UNCONFIRMED,
            "quota_deducted": False,
            "latency_ms": round((time.time() - t0) * 1000, 2),
            "message": "Yêu cầu chỉ định loại cây trồng hợp lệ (field: 'crop'). Danh sách hỗ trợ: coffee, black_pepper, rice, tomato, maize, bell_pepper."
        })

    if not canonical_crop.get("has_disease_model", False):
        return JSONResponse(status_code=422, content={
            "success": False,
            "status": "unsupported_crop",
            "validation_state": STATE_UNSUPPORTED_CROP,
            "quota_deducted": False,
            "latency_ms": round((time.time() - t0) * 1000, 2),
            "message": canonical_crop.get("unsupported_reason") or f"Cây '{canonical_crop['name_vi']}' hiện chưa có mô hình chẩn đoán bệnh cục bộ."
        })

    # 5. Run Real Inference Pipeline
    res = engine.predict(
        data,
        crop_id=canonical_crop["crop_id"],
        mode="canonical_specialist",
        dev_pro_authorized=plan["has_vip_models"],
        user_entitled=plan["has_vip_models"]
    )

    val_info = res.get("validation", {})
    val_status = val_info.get("status", "LEAF_VALID")
    val_state = res.get("validation_state", "DIAGNOSIS_AVAILABLE")
    is_diagnostic = (val_state in (STATE_DIAGNOSIS_AVAILABLE, STATE_DIAGNOSIS_UNCERTAIN)) and res.get("success", False)
    latency_ms = round((time.time() - t0) * 1000, 2)

    # 6. Leaf & Scope Gate Rejection: Zero Quota Deduction
    if not is_diagnostic:
        with gari_b2b._B2B_LOCK:
            with gari_b2b.get_db_connection() as conn:
                conn.execute(\"\"\"
                INSERT INTO usage_metering (organization_id, api_key_id, caller_type, model_name, crop_id, status, quota_deducted, latency_ms)
                VALUES (?, ?, 'api_key', ?, ?, 'validation_rejected', 0, ?)
                \"\"\", (org_id, api_key_id, str(canonical_crop["crop_id"]), canonical_crop["crop_id"], latency_ms))
                conn.commit()

        return JSONResponse(status_code=422, content={
            "success": False,
            "status": res.get("status", val_status.lower()),
            "validation_state": val_state,
            "validation": val_info,
            "quota_deducted": False,
            "latency_ms": latency_ms,
            "message": res.get("message") or val_info.get("message_vi", "Ảnh chưa phù hợp để chẩn đoán lá cây.")
        })

    # 7. Deduct Organization Quota Atomically & Meter Usage
    crop_resolved = res.get("crop", canonical_crop["crop_id"])
    disease_resolved = res.get("disease_name_vi", res.get("prediction"))
    model_resolved = res.get("model_name") or res.get("model", {}).get("name", "Gari ConvNeXt")

    deducted = gari_b2b.deduct_org_quota_atomic(
        org_id=org_id,
        api_key_id=api_key_id,
        caller_type="api_key",
        model_name=model_resolved,
        crop_id=crop_resolved,
        disease_predicted=disease_resolved,
        latency_ms=latency_ms
    )

    updated_quota = gari_b2b.get_organization_quota_status(org_id)
\n"""
    content = content[:idx_v1_start] + v1_replacement + content[idx_v1_end:]

# 3. Patch predict endpoint routing & gate
p_target_start = "        # Part 3: Model Routing & VIP Model Protection"
p_target_end = "        # Enrich prediction with agricultural knowledge if diagnosis was run"

idx_p_start = content.find(p_target_start)
idx_p_end = content.find(p_target_end)

if idx_p_start == -1 or idx_p_end == -1 or idx_p_start >= idx_p_end:
    print(f"Error finding predict targets: start={idx_p_start}, end={idx_p_end}")
else:
    predict_replacement = """        # Part 3: Canonical Crop Scope Gate Enforcement
        target_crop = crop or crop_name or crop_id or crop_query
        canonical_crop = resolve_canonical_crop(target_crop)

        if not canonical_crop:
            val_reject_content = {
                "success": False,
                "status": "crop_unconfirmed",
                "validation_state": STATE_CROP_UNCONFIRMED,
                "diagnosis_status": "rejected_invalid_image",
                "quota": quota_info,
                "quota_deducted": False,
                "quota_notice": "Lượt phân loại của bạn được giữ nguyên (không bị trừ).",
                "crop_id": None,
                "crop_name_vi": None,
                "disease_id": None,
                "disease_name_vi": None,
                "confidence": 0.0,
                "confidence_percent": 0.0,
                "warning": "Vui lòng chọn loại cây trồng trước khi chẩn đoán.",
                "message": "Vui lòng chọn loại cây trồng trước khi chẩn đoán.",
                "reason": "Hệ thống yêu cầu xác nhận loại cây để định tuyến đến đúng mô hình chuyên biệt, tránh sai lệch bệnh học giữa các loài cây."
            }
            return JSONResponse(val_reject_content)

        if not canonical_crop.get("has_disease_model", False):
            unsupported_msg = canonical_crop.get("unsupported_reason") or f"Cây {canonical_crop['name_vi']} hiện chưa có mô hình chẩn đoán bệnh cục bộ."
            val_reject_content = {
                "success": False,
                "status": "unsupported_crop",
                "validation_state": STATE_UNSUPPORTED_CROP,
                "diagnosis_status": "rejected_invalid_image",
                "quota": quota_info,
                "quota_deducted": False,
                "quota_notice": "Lượt phân loại của bạn được giữ nguyên (không bị trừ).",
                "crop_id": canonical_crop["crop_id"],
                "crop_name_vi": canonical_crop["name_vi"],
                "disease_id": None,
                "disease_name_vi": None,
                "confidence": 0.0,
                "confidence_percent": 0.0,
                "warning": unsupported_msg,
                "message": unsupported_msg,
                "reason": unsupported_msg
            }
            return JSONResponse(val_reject_content)

        target_model_dir = canonical_crop["model_dir"]
        entry = engine.get_model_entry(target_model_dir)
        if not entry or not entry.weight_path.exists():
            val_reject_content = {
                "success": False,
                "status": "model_unavailable",
                "validation_state": STATE_MODEL_UNAVAILABLE,
                "diagnosis_status": "rejected_invalid_image",
                "quota": quota_info,
                "quota_deducted": False,
                "quota_notice": "Lượt phân loại của bạn được giữ nguyên (không bị trừ).",
                "crop_id": canonical_crop["crop_id"],
                "crop_name_vi": canonical_crop["name_vi"],
                "confidence": 0.0,
                "warning": f"Mô hình AI chẩn đoán cho cây '{canonical_crop['name_vi']}' hiện không khả dụng trên máy chủ.",
                "message": f"Mô hình AI chẩn đoán cho cây '{canonical_crop['name_vi']}' hiện không khả dụng trên máy chủ."
            }
            return JSONResponse(val_reject_content)

        t_preflight = time.perf_counter()
        t_infer_start = time.perf_counter()
        try:
            inference_task = asyncio.create_task(asyncio.to_thread(
                engine.predict,
                data,
                crop_id=canonical_crop["crop_id"],
                mode="canonical_specialist",
                dev_pro_authorized=is_pro_authorized,
                user_entitled=is_pro_authorized
            ))
            res = await asyncio.wait_for(
                asyncio.shield(inference_task),
                timeout=gari_config.INFERENCE_TIMEOUT_SECONDS
            )
        except asyncio.TimeoutError:
            inference_continues_in_background = True
            def _release_slot_when_finished(task: asyncio.Task) -> None:
                try:
                    task.result()
                except Exception as background_error:
                    logger.warning("[DIAGNOSE_TIMEOUT_COMPLETION] req_id=%s error=%s", request_id, background_error)
                finally:
                    INFERENCE_SEMAPHORE.release()
            inference_task.add_done_callback(_release_slot_when_finished)
            logger.warning("[DIAGNOSE_TIMEOUT] req_id=%s timeout_seconds=%s", request_id, gari_config.INFERENCE_TIMEOUT_SECONDS)
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="Yêu cầu xử lý quá thời gian. Bạn có thể thử lại."
            )
        except MemoryError as mem_err:
            logger.error("AI Model memory budget exceeded: %s", mem_err)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Máy chủ AI hiện đang chịu tải bộ nhớ cao. Vui lòng thử lại sau vài giây."
            )
        except (RuntimeError, ValueError) as model_err:
            logger.error("AI Model inference failure: %s", model_err)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Dịch vụ mô hình AI chẩn đoán hiện không khả dụng: {model_err}"
            )

        t_infer_end = time.perf_counter()
        res["image_url"] = image_web_url
        res["mode"] = "canonical_specialist"

        # -------------------------------------------------------------
        # Leaf Validation & Diagnostic Scope Enforcement
        # -------------------------------------------------------------
        val_info = res.get("validation", {})
        val_status = val_info.get("status", "LEAF_VALID")
        val_state = res.get("validation_state", "DIAGNOSIS_AVAILABLE")
        is_diagnostic = (val_state in (STATE_DIAGNOSIS_AVAILABLE, STATE_DIAGNOSIS_UNCERTAIN)) and res.get("success", False)
        total_pipeline_ms = (time.perf_counter() - t_req_received) * 1000.0

        if not is_diagnostic:
            action_guidance = gari_knowledge.get_action_guidance(
                crop_id=canonical_crop["crop_id"],
                disease_id=None,
                confidence=0.0,
                is_healthy=False,
                diagnosis_status="rejected_invalid_image"
            )
            gari_database.log_audit_metric(
                event_type="validation_rejected",
                model_name=str(canonical_crop["crop_id"]),
                crop_id=canonical_crop["crop_id"],
                rejection_reason=val_state,
                is_vip=is_pro_authorized,
                user_id=user_id_val,
                client_id=client_id,
                latency_ms=res.get("inference_time_ms", 0.0)
            )
            val_reject_content = {
                "success": False,
                "status": res.get("status", val_status.lower()),
                "validation_state": val_state,
                "diagnosis_status": "rejected_invalid_image",
                "validation": val_info,
                "action_guidance": action_guidance,
                "quota": quota_info,
                "quota_deducted": False,
                "quota_notice": "Lượt phân loại của bạn được giữ nguyên (không bị trừ).",
                "mode": "canonical_specialist",
                "crop_id": canonical_crop["crop_id"],
                "crop_name_vi": canonical_crop["name_vi"],
                "disease_id": None,
                "disease_name_vi": None,
                "model_id": None,
                "confidence": 0.0,
                "confidence_percent": 0.0,
                "image_url": image_web_url,
                "inference_time_ms": res.get("inference_time_ms", 0.0),
                "warning": res.get("message") or val_info.get("message_vi"),
                "message": res.get("message") or val_info.get("message_vi"),
                "reason": res.get("reason"),
                "quality_metrics": res.get("quality_metrics", {})
            }
            try:
                gari_idempotency.complete_idempotency(
                    idempotency_key=idem_key,
                    fencing_token=fencing_token,
                    response_data=val_reject_content,
                    quota_deducted=False
                )
            except Exception as e_idem:
                logger.warning("[IDEMPOTENCY] Non-fatal error persisting validation rejection: %s", e_idem)
            return JSONResponse(val_reject_content)

        # -------------------------------------------------------------
        # Atomic Quota Deduction: Organization or Personal
        # -------------------------------------------------------------
        if org_context:
            gari_b2b.deduct_org_quota_atomic(
                org_id=target_org_id,
                user_id=current_user["id"] if current_user else None,
                caller_type="web_organization",
                model_name=res.get("model_name", "Gari ConvNeXt"),
                crop_id=res.get("crop", canonical_crop["crop_id"]),
                disease_predicted=res.get("prediction"),
                latency_ms=res.get("inference_time_ms", 0.0)
            )
            res["organization_quota"] = gari_b2b.get_organization_quota_status(target_org_id)
            res["quota_deducted"] = True
        else:
            res["quota"] = quota_info
            res["quota_deducted"] = not is_pro_authorized

        t_quota_deduct = time.perf_counter()
        best_class = res.get("class_id", "")
        crop_id_resolved = res.get("crop", canonical_crop["crop_id"])

        gari_database.log_audit_metric(
            event_type="diagnosis_success",
            model_name=res.get("model_name", "Gari ConvNeXt"),
            crop_id=crop_id_resolved,
            is_vip=is_pro_authorized,
            user_id=user_id_val,
            client_id=client_id,
            latency_ms=res.get("inference_time_ms", 0.0)
        )
\n"""
    content = content[:idx_p_start] + predict_replacement + content[idx_p_end:]

api_path.write_text(content, encoding="utf-8")
print("SUCCESS: api_server.py patched successfully!")
