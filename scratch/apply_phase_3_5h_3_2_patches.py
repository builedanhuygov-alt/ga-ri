import os
import sys

# -----------------------------------------------------------------------------
# 1. Patch gari_database.py
# -----------------------------------------------------------------------------
with open('gari_database.py', 'r', encoding='utf-8') as f:
    db_content = f.read()

old_save_def = 'def save_diagnosis(data: Dict[str, Any], user_id: Optional[int] = None) -> Dict[str, Any]:\n    with get_connection() as conn:\n        cursor = conn.cursor()'

new_save_def = '''def save_diagnosis(
    data: Dict[str, Any], 
    user_id: Optional[int] = None,
    conn: Optional[sqlite3.Connection] = None
) -> Dict[str, Any]:
    should_commit = False
    if conn is not None:
        active_conn = conn
    else:
        active_conn = get_connection()
        should_commit = True

    try:
        cursor = active_conn.cursor()'''

if old_save_def in db_content:
    db_content = db_content.replace(old_save_def, new_save_def, 1)
    
    # Also adjust commit and return logic inside save_diagnosis
    old_end = '''        conn.commit()
        new_id = cursor.lastrowid

        # If linked to a plot, record timeline event
        if plot_val:
            try:
                cursor.execute("""
                    INSERT INTO plot_timeline_events (
                        plot_id, user_id, organization_id, event_type, diagnosis_id, monitoring_status, notes
                    ) VALUES (?, ?, ?, 'diagnosis', ?, ?, ?)
                """, (
                    plot_val,
                    actual_user_id or 1,
                    org_val,
                    new_id,
                    mon_status,
                    data.get("user_notes") or f"Ghi nhận chẩn đoán AI: {data.get('disease_name_vi', data.get('predicted_disease', 'Mầm bệnh'))}"
                ))
                cursor.execute("UPDATE farm_plots SET monitoring_status = ? WHERE id = ?", (mon_status, plot_val))
                conn.commit()
            except Exception as e:
                logger.warning(f"Failed to record timeline event for plot {plot_val}: {e}")

        return get_diagnosis(new_id, user_id=actual_user_id)  # type: ignore'''

    new_end = '''        if should_commit:
            active_conn.commit()
        new_id = cursor.lastrowid

        # If linked to a plot, record timeline event
        if plot_val:
            try:
                cursor.execute("""
                    INSERT INTO plot_timeline_events (
                        plot_id, user_id, organization_id, event_type, diagnosis_id, monitoring_status, notes
                    ) VALUES (?, ?, ?, 'diagnosis', ?, ?, ?)
                """, (
                    plot_val,
                    actual_user_id or 1,
                    org_val,
                    new_id,
                    mon_status,
                    data.get("user_notes") or f"Ghi nhận chẩn đoán AI: {data.get('disease_name_vi', data.get('predicted_disease', 'Mầm bệnh'))}"
                ))
                cursor.execute("UPDATE farm_plots SET monitoring_status = ? WHERE id = ?", (mon_status, plot_val))
                if should_commit:
                    active_conn.commit()
            except Exception as e:
                logger.warning(f"Failed to record timeline event for plot {plot_val}: {e}")

        if not should_commit:
            cursor.execute("SELECT * FROM diagnoses WHERE id = ?", (new_id,))
            row = cursor.fetchone()
            return _format_diagnosis_row(dict(row)) if row else {"id": new_id, "diagnosis_id": new_id, "model_version": model_ver}
        else:
            return get_diagnosis(new_id, user_id=actual_user_id)  # type: ignore
    finally:
        if should_commit:
            active_conn.close()'''
            
    if old_end in db_content:
        db_content = db_content.replace(old_end, new_end, 1)
        with open('gari_database.py', 'w', encoding='utf-8') as f:
            f.write(db_content)
        print("[SUCCESS] Patched gari_database.py (save_diagnosis accepts external conn).")
    else:
        print("[ERROR] Could not find old_end in gari_database.py")
else:
    print("[ERROR] Could not find old_save_def in gari_database.py")

# -----------------------------------------------------------------------------
# 2. Patch gari_idempotency.py
# -----------------------------------------------------------------------------
with open('gari_idempotency.py', 'r', encoding='utf-8') as f:
    idemp_content = f.read()

old_atomic_func = '''def atomic_deduct_and_complete(
    idempotency_key: str,
    fencing_token: int,
    client_identifier: str,
    user_id: Optional[int],
    is_vip: bool,
    response_data: Dict[str, Any],
    db_path: Optional[str] = None
) -> Tuple[bool, Dict[str, Any]]:'''

new_atomic_func = '''def atomic_deduct_and_complete(
    idempotency_key: str,
    fencing_token: int,
    client_identifier: str,
    user_id: Optional[int],
    is_vip: bool,
    response_data: Dict[str, Any],
    diagnosis_data: Optional[Dict[str, Any]] = None,
    deduct_quota: bool = True,
    db_path: Optional[str] = None
) -> Tuple[bool, Dict[str, Any]]:'''

old_atomic_body = '''            # 2. Atomic Quota Deduction inside the SAME transaction
            # VIP accounts are unlimited; metered free/guest accounts increment used_count
            cursor.execute("SELECT quota_limit, used_count FROM user_quotas WHERE client_identifier = ?", (client_identifier,))
            q_row = cursor.fetchone()
            if q_row:
                limit = q_row["quota_limit"]
                cursor.execute("""
                UPDATE user_quotas
                SET used_count = used_count + 1,
                    last_used_at = CURRENT_TIMESTAMP,
                    updated_at = CURRENT_TIMESTAMP
                WHERE client_identifier = ?
                """, (client_identifier,))
            else:
                # Insert initial quota row
                cursor.execute("""
                INSERT INTO user_quotas (
                    user_id, client_identifier, quota_limit, used_count, cycle_start, cycle_end
                ) VALUES (?, ?, 5, 1, CURRENT_TIMESTAMP, datetime('now', '+1 day'))
                """, (user_id, client_identifier))

            # 3. Update idempotency_records to COMPLETED with quota_deducted = 1
            cursor.execute("""
            UPDATE idempotency_records
            SET status = 'COMPLETED',
                response_json = ?,
                quota_deducted = 1,
                completed_at = ?,
                updated_at = ?
            WHERE idempotency_key = ? AND fencing_token = ? AND status = 'PROCESSING'
            """, (serialized_response, now_iso, now_iso, idempotency_key, fencing_token))'''

new_atomic_body = '''            # 2. Save Diagnosis Record inside the SAME Transaction (Only if Fencing Token is Valid)
            saved_diag_id = None
            if diagnosis_data:
                import gari_database
                diag_record = gari_database.save_diagnosis(
                    data=diagnosis_data,
                    user_id=user_id,
                    conn=conn
                )
                saved_diag_id = diag_record.get("id") or diag_record.get("diagnosis_id")
                if saved_diag_id:
                    response_data["id"] = saved_diag_id
                    response_data["saved_diagnosis_id"] = saved_diag_id
                    response_data["diagnosis_id"] = saved_diag_id
                    response_data["farm_plot_id"] = diagnosis_data.get("farm_plot_id")
                    response_data["actor_user_id"] = user_id
                    response_data["organization_id"] = diagnosis_data.get("organization_id")
                    response_data["model_version"] = diag_record.get("model_version", "2026.1")

            # 3. Atomic Quota Deduction inside the SAME transaction
            if deduct_quota and not is_vip:
                cursor.execute("SELECT quota_limit, used_count FROM user_quotas WHERE client_identifier = ?", (client_identifier,))
                q_row = cursor.fetchone()
                if q_row:
                    limit = q_row["quota_limit"]
                    cursor.execute("""
                    UPDATE user_quotas
                    SET used_count = used_count + 1,
                        last_used_at = CURRENT_TIMESTAMP,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE client_identifier = ?
                    """, (client_identifier,))
                else:
                    # Insert initial quota row
                    cursor.execute("""
                    INSERT INTO user_quotas (
                        user_id, client_identifier, quota_limit, used_count, cycle_start, cycle_end
                    ) VALUES (?, ?, 5, 1, CURRENT_TIMESTAMP, datetime('now', '+1 day'))
                    """, (user_id, client_identifier))

            # 4. Update idempotency_records to COMPLETED with serialized response (containing diagnosis ID)
            # Re-serialize to capture saved_diagnosis_id
            serialized_response = json.dumps(response_data, ensure_ascii=False)
            quota_deducted_val = 1 if (deduct_quota and not is_vip) else 0

            cursor.execute("""
            UPDATE idempotency_records
            SET status = 'COMPLETED',
                response_json = ?,
                quota_deducted = ?,
                completed_at = ?,
                updated_at = ?
            WHERE idempotency_key = ? AND fencing_token = ? AND status = 'PROCESSING'
            """, (serialized_response, quota_deducted_val, now_iso, now_iso, idempotency_key, fencing_token))'''

old_return_block = '''            conn.commit()
            return True, {
                "used_count": used,
                "quota_limit": q_limit,
                "remaining": remaining,
                "can_classify": remaining > 0 or q_limit == -1
            }'''

new_return_block = '''            conn.commit()
            return True, {
                "used_count": used,
                "quota_limit": q_limit,
                "remaining": remaining,
                "can_classify": remaining > 0 or q_limit == -1,
                "saved_diagnosis_id": saved_diag_id
            }'''

if old_atomic_func in idemp_content and old_atomic_body in idemp_content:
    idemp_content = idemp_content.replace(old_atomic_func, new_atomic_func, 1)
    idemp_content = idemp_content.replace(old_atomic_body, new_atomic_body, 1)
    idemp_content = idemp_content.replace(old_return_block, new_return_block, 1)
    with open('gari_idempotency.py', 'w', encoding='utf-8') as f:
        f.write(idemp_content)
    print("[SUCCESS] Patched gari_idempotency.py (atomic_deduct_and_complete covers diagnoses table).")
else:
    print("[ERROR] Could not find atomic target blocks in gari_idempotency.py")

# -----------------------------------------------------------------------------
# 3. Patch api_server.py (Anomaly A & Anomaly B)
# -----------------------------------------------------------------------------
with open('api_server.py', 'r', encoding='utf-8') as f:
    api_content = f.read()

# Anomaly B: Remove /firebase-client.js from STATIC_FILES and _EXEMPT_EXACT_PATHS
if '"/firebase-client.js": FRONTEND2_DIR / "firebase-client.js",\n' in api_content:
    api_content = api_content.replace('    "/firebase-client.js": FRONTEND2_DIR / "firebase-client.js",\n', '')
    print("[SUCCESS] Removed /firebase-client.js from STATIC_FILES in api_server.py")

if '    "/firebase-client.js",\n' in api_content:
    api_content = api_content.replace('    "/firebase-client.js",\n', '')
    print("[SUCCESS] Removed /firebase-client.js from _EXEMPT_EXACT_PATHS in api_server.py")

# Anomaly A: In predict(), defer save_diagnosis to atomic_deduct_and_complete
old_diag_block = '''        # Save to diagnosis history only if requested
        saved_diag_id = None
        if save_history and diagnosis_status in ("diagnosed", "needs_review", "unknown_or_unsupported"):
            user_id = current_user["id"] if current_user else None
            severity_val = res.get("severity", "MEDIUM")
            if diagnosis_status == "needs_review":
                severity_val = "UNCERTAIN"

            diag_record = gari_database.save_diagnosis({
                "farm_id": f_id,
                "plot_id": p_id,
                "farm_plot_id": p_id,
                "organization_id": target_org_id,
                "farm_name": farm_name,
                "crop_id": crop_id_resolved or "Unknown",
                "crop_name": res.get("crop_name", crop_id_resolved or "Không xác định"),
                "image_path": image_web_url if user_consented else None,
                "attention_path": res.get("attention_image_url"),
                "overlay_path": res.get("overlay_image_url"),
                "regions": res.get("regions", []),
                "predicted_disease": res.get("prediction", "Chưa đủ cơ sở xác định"),
                "disease_name_vi": res.get("disease_name_vi", res.get("prediction", "Chưa đủ cơ sở xác định")),
                "confidence": conf_val,
                "confidence_percent": round(conf_val * 100, 2),
                "severity": severity_val,
                "top_predictions": res.get("top_predictions", []),
                "model_name": res.get("model", {}).get("name", "Gari ConvNeXt"),
                "model_arch": res.get("model", {}).get("arch", "convnext_small"),
                "model_version": res.get("model", {}).get("version", "2026.1") or "2026.1",
                "diagnosis_status": diagnosis_status,
                "monitoring_status": "open",
                "monitoring_notes": notes or "",
                "consent_store_image": user_consented,
                "inference_time_ms": res.get("inference_time_ms", 0.0),
                "device": res.get("model", {}).get("device", "cpu"),
                "user_notes": notes or "",
                "growth_stage": growth_stage,
                "user_symptoms": user_symptoms,
                "field_conditions": field_conditions,
                "image_references": image_references
            }, user_id=user_id)
            saved_diag_id = diag_record["id"]
            res["saved_diagnosis_id"] = saved_diag_id
            res["diagnosis_id"] = saved_diag_id
            res["id"] = saved_diag_id
            res["farm_plot_id"] = p_id
            res["actor_user_id"] = user_id
            res["organization_id"] = target_org_id
            res["model_version"] = diag_record.get("model_version", "2026.1")'''

new_diag_block = '''        # Phase 3.5H.3.2: Prepare diagnosis history payload (deferred to atomic single-transaction commit)
        saved_diag_id = None
        diagnosis_payload_to_save = None
        if save_history and diagnosis_status in ("diagnosed", "needs_review", "unknown_or_unsupported"):
            user_id = current_user["id"] if current_user else None
            severity_val = res.get("severity", "MEDIUM")
            if diagnosis_status == "needs_review":
                severity_val = "UNCERTAIN"

            diagnosis_payload_to_save = {
                "farm_id": f_id,
                "plot_id": p_id,
                "farm_plot_id": p_id,
                "organization_id": target_org_id,
                "farm_name": farm_name,
                "crop_id": crop_id_resolved or "Unknown",
                "crop_name": res.get("crop_name", crop_id_resolved or "Không xác định"),
                "image_path": image_web_url if user_consented else None,
                "attention_path": res.get("attention_image_url"),
                "overlay_path": res.get("overlay_image_url"),
                "regions": res.get("regions", []),
                "predicted_disease": res.get("prediction", "Chưa đủ cơ sở xác định"),
                "disease_name_vi": res.get("disease_name_vi", res.get("prediction", "Chưa đủ cơ sở xác định")),
                "confidence": conf_val,
                "confidence_percent": round(conf_val * 100, 2),
                "severity": severity_val,
                "top_predictions": res.get("top_predictions", []),
                "model_name": res.get("model", {}).get("name", "Gari ConvNeXt"),
                "model_arch": res.get("model", {}).get("arch", "convnext_small"),
                "model_version": res.get("model", {}).get("version", "2026.1") or "2026.1",
                "diagnosis_status": diagnosis_status,
                "monitoring_status": "open",
                "monitoring_notes": notes or "",
                "consent_store_image": user_consented,
                "inference_time_ms": res.get("inference_time_ms", 0.0),
                "device": res.get("model", {}).get("device", "cpu"),
                "user_notes": notes or "",
                "growth_stage": growth_stage,
                "user_symptoms": user_symptoms,
                "field_conditions": field_conditions,
                "image_references": image_references
            }'''

old_completion_block = '''        # Phase 3.5H.3: Single-Transaction Atomic Quota Deduction & Fenced Idempotency Completion (F-01, F-02, F-04)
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
        except gari_idempotency.StaleOwnershipError as e_stale:'''

new_completion_block = '''        # Phase 3.5H.3.2: Unified Single-Transaction Fencing, Diagnosis History, Quota & Idempotency
        quota_was_deducted = False
        should_deduct = (not is_pro_authorized and not org_context)
        try:
            success_atomic, quota_info_atomic = gari_idempotency.atomic_deduct_and_complete(
                idempotency_key=idem_key,
                fencing_token=fencing_token,
                client_identifier=client_id,
                user_id=user_id_val,
                is_vip=is_pro_authorized,
                response_data=res,
                diagnosis_data=diagnosis_payload_to_save,
                deduct_quota=should_deduct
            )
            if should_deduct:
                res["quota"] = quota_info_atomic
                res["quota_deducted"] = True
                quota_was_deducted = True
            saved_diag_id = quota_info_atomic.get("saved_diagnosis_id")
            if saved_diag_id:
                res["saved_diagnosis_id"] = saved_diag_id
                res["diagnosis_id"] = saved_diag_id
                res["id"] = saved_diag_id
                res["farm_plot_id"] = p_id
                res["actor_user_id"] = current_user["id"] if current_user else None
                res["organization_id"] = target_org_id
        except gari_idempotency.StaleOwnershipError as e_stale:'''

if old_diag_block in api_content and old_completion_block in api_content:
    api_content = api_content.replace(old_diag_block, new_diag_block, 1)
    api_content = api_content.replace(old_completion_block, new_completion_block, 1)
    with open('api_server.py', 'w', encoding='utf-8') as f:
        f.write(api_content)
    print("[SUCCESS] Patched api_server.py (deferred diagnosis save to atomic transaction).")
else:
    print("[ERROR] Could not find predict blocks in api_server.py")
