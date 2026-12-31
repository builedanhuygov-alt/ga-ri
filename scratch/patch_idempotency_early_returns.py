"""
Patches api_server.py so early returns in predict() also finalize the idempotency record.
"""
import sys

API_SERVER_PATH = "api_server.py"

with open(API_SERVER_PATH, "r", encoding="utf-8") as f:
    content = f.read()

# 1. Quota exhausted - org
OLD_ORG_EXHAUSTED = """        if org_context:
            org_q_info = org_context["quota"]
            if not org_q_info["can_classify"]:"""

NEW_ORG_EXHAUSTED = """        if org_context:
            org_q_info = org_context["quota"]
            if not org_q_info["can_classify"]:
                gari_idempotency.fail_idempotency(idem_key, "org_quota_exhausted")"""

if OLD_ORG_EXHAUSTED in content and "fail_idempotency(idem_key, \"org_quota_exhausted\")" not in content:
    content = content.replace(OLD_ORG_EXHAUSTED, NEW_ORG_EXHAUSTED, 1)
    print("Handled org quota exhausted idempotency")

# 2. Quota exhausted - personal / guest
OLD_USER_EXHAUSTED = """            if not can_proceed:
                gari_database.log_audit_metric("""

NEW_USER_EXHAUSTED = """            if not can_proceed:
                gari_idempotency.fail_idempotency(idem_key, "quota_exhausted")
                gari_database.log_audit_metric("""

if OLD_USER_EXHAUSTED in content and "fail_idempotency(idem_key, \"quota_exhausted\")" not in content:
    content = content.replace(OLD_USER_EXHAUSTED, NEW_USER_EXHAUSTED, 1)
    print("Handled user quota exhausted idempotency")

# 3. Validation rejected (val_status != "LEAF_VALID")
OLD_VAL_REJECT = """            return JSONResponse({
                "success": False,
                "status": val_status.lower(),
                "diagnosis_status": "rejected_invalid_image",
                "validation": val_info,
                "action_guidance": action_guidance,
                "quota": quota_info,
                "quota_deducted": False,
                "quota_notice": "Lượt phân loại của bạn được giữ nguyên (không bị trừ).",
                "mode": target_mode,
                "crop_id": None,
                "crop_name_vi": None,
                "disease_id": None,
                "disease_name_vi": None,
                "model_id": None,
                "confidence": 0.0,
                "confidence_percent": 0.0,
                "image_url": image_web_url,
                "inference_time_ms": res.get("inference_time_ms", 0.0),
                "warning": val_info.get("message_vi"),
                "message": val_info.get("message_vi"),
                "quality_metrics": res.get("quality_metrics", {})
            })"""

NEW_VAL_REJECT = """            val_reject_content = {
                "success": False,
                "status": val_status.lower(),
                "diagnosis_status": "rejected_invalid_image",
                "validation": val_info,
                "action_guidance": action_guidance,
                "quota": quota_info,
                "quota_deducted": False,
                "quota_notice": "Lượt phân loại của bạn được giữ nguyên (không bị trừ).",
                "mode": target_mode,
                "crop_id": None,
                "crop_name_vi": None,
                "disease_id": None,
                "disease_name_vi": None,
                "model_id": None,
                "confidence": 0.0,
                "confidence_percent": 0.0,
                "image_url": image_web_url,
                "inference_time_ms": res.get("inference_time_ms", 0.0),
                "warning": val_info.get("message_vi"),
                "message": val_info.get("message_vi"),
                "quality_metrics": res.get("quality_metrics", {})
            }
            try:
                gari_idempotency.complete_idempotency(
                    idempotency_key=idem_key,
                    response_data=val_reject_content,
                    quota_deducted=False
                )
            except Exception as e_idem:
                logger.warning("[IDEMPOTENCY] Non-fatal error persisting validation rejection: %s", e_idem)
            return JSONResponse(val_reject_content)"""

if OLD_VAL_REJECT in content:
    content = content.replace(OLD_VAL_REJECT, NEW_VAL_REJECT, 1)
    print("Handled validation rejected idempotency completion")

with open(API_SERVER_PATH, "w", encoding="utf-8") as f:
    f.write(content)

print("Early returns idempotency patched successfully.")
