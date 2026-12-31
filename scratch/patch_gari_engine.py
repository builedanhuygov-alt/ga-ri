import sys
from pathlib import Path

engine_path = Path("gari_inference_engine.py")
content = engine_path.read_text(encoding="utf-8")

target_start = "    def run_chili_disease_model(self, img: Image.Image) -> Dict[str, Any]:"
target_end = "    def warmup(self):"

idx1 = content.find(target_start)
idx2 = content.find(target_end)

if idx1 == -1 or idx2 == -1 or idx1 >= idx2:
    print(f"Error: target anchors not found. idx1={idx1}, idx2={idx2}")
    sys.exit(1)

replacement = '''    def run_bell_pepper_disease_model(self, img: Image.Image) -> Dict[str, Any]:
        """
        Runs PlantVillage Model tong specifically focused on Bell Pepper pathology:
        - Pepper,_bell___Bacterial_spot (Bệnh đốm vi khuẩn trên ớt chuông)
        - Pepper,_bell___healthy (Lá ớt chuông khỏe mạnh)
        """
        net, entry = self.load_model("Model tong")
        tensor = entry.preprocess(img).to(self.device)
        with torch.no_grad():
            out = net(tensor)
            logits = out.logits if hasattr(out, "logits") else out
            
        chili_indices = [i for i, c in enumerate(entry.classes) if "pepper" in c.lower()]
        if not chili_indices:
            probs = torch.softmax(logits, dim=1)[0]
            best_idx = torch.argmax(probs).item()
            best_class = entry.classes[best_idx]
            best_score = float(probs[best_idx])
            top_predictions = [{
                "class_id": best_class,
                "label": localize_disease(best_class),
                "name_vi": localize_disease(best_class),
                "confidence": round(best_score, 4),
                "confidence_percent": round(best_score * 100, 2)
            }]
        else:
            chili_logits = logits[0, chili_indices]
            chili_probs = torch.softmax(chili_logits, dim=0)
            best_local_idx = torch.argmax(chili_probs).item()
            best_idx = chili_indices[best_local_idx]
            best_class = entry.classes[best_idx]
            best_score = float(chili_probs[best_local_idx])
            top_predictions = []
            for l_idx, p_val in enumerate(chili_probs.tolist()):
                c_idx = chili_indices[l_idx]
                c_name = entry.classes[c_idx]
                c_label = localize_disease(c_name)
                top_predictions.append({
                    "class_id": c_name,
                    "label": c_label,
                    "name_vi": c_label,
                    "confidence": round(p_val, 4),
                    "confidence_percent": round(p_val * 100, 2)
                })
            top_predictions.sort(key=lambda x: x["confidence"], reverse=True)

        name_vi = localize_disease(best_class)
        return {
            "disease_id": best_class,
            "disease_name_vi": name_vi,
            "disease_score": best_score,
            "top_predictions": top_predictions,
            "model_name": "Model tong (ViT PlantVillage - Bell Pepper)",
            "model_id": "Model tong (ViT PlantVillage)",
            "model_arch": entry.arch,
            "localization": None,
            "entry": entry
        }

    # Backward-compatibility alias
    run_chili_disease_model = run_bell_pepper_disease_model

    def predict(
        self,
        image_input: Any,
        crop_id: Optional[str] = None,
        mode: Optional[str] = "canonical_specialist",
        dev_pro_authorized: bool = False,
        user_entitled: bool = False,
        top_k: int = 5
    ) -> Dict[str, Any]:
        """
        SAFE MODEL ROUTING & CROP SCOPE GATEWAY PIPELINE
        """
        start_ts = time.perf_counter()
        norm_mode = "canonical_specialist"

        # 1. Load and decode PIL Image
        if isinstance(image_input, (bytes, bytearray)):
            img = Image.open(io.BytesIO(image_input))
        elif isinstance(image_input, Image.Image):
            img = image_input
        elif hasattr(image_input, "read"):
            data = image_input.read()
            img = Image.open(io.BytesIO(data))
        else:
            raise ValueError(f"Unsupported image input type: {type(image_input)}")

        img = ImageOps.exif_transpose(img).convert("RGB")
        logger.info("[INFERENCE_START] crop_hint=%s input_dims=(%d, %d)", crop_id, img.width, img.height)
        
        # -------------------------------------------------------------
        # STEP 1 — LEAF VALIDATION GATE (MUST RUN FIRST)
        # -------------------------------------------------------------
        gate_res = validate_leaf_gate(img)
        validation_status = gate_res["status"]
        validation_score = gate_res["score"]
        validation_msg = gate_res["message_vi"]

        if validation_status != "LEAF_VALID":
            elapsed_ms = round((time.perf_counter() - start_ts) * 1000.0, 2)
            logger.info(
                "[INFERENCE_GATE_STOP] gate_status=%s score=%.3f rule=%s elapsed_ms=%.2f",
                validation_status, validation_score, gate_res.get("decision_rule"), elapsed_ms
            )
            v_state = STATE_NOT_A_LEAF if validation_status == "NOT_A_LEAF" else STATE_IMAGE_QUALITY_LOW
            return {
                "success": False,
                "status": validation_status.lower(),
                "validation_state": v_state,
                "validation": {
                    "status": validation_status,
                    "score": validation_score,
                    "message_vi": validation_msg
                },
                "quota_deducted": False,
                "mode": norm_mode,
                "crop_id": None,
                "crop_name_vi": None,
                "disease_id": None,
                "disease_name_vi": None,
                "model_id": None,
                "model_name": None,
                "confidence": 0.0,
                "confidence_percent": 0.0,
                "prediction": "Ảnh chưa phù hợp để chẩn đoán",
                "message": validation_msg,
                "reason": validation_msg,
                "warning": validation_msg,
                "quality_metrics": gate_res["metrics"],
                "inference_time_ms": elapsed_ms,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }

        validation_dict = {
            "status": "LEAF_VALID",
            "score": validation_score,
            "message_vi": None
        }

        # -------------------------------------------------------------
        # STEP 2 — CROP SCOPE GATE & CANONICAL RESOLUTION
        # -------------------------------------------------------------
        canonical_crop = resolve_canonical_crop(crop_id)
        if not canonical_crop:
            elapsed_ms = round((time.perf_counter() - start_ts) * 1000.0, 2)
            logger.info("[CROP_SCOPE_GATE_STOP] status=CROP_UNCONFIRMED crop_input=%s elapsed_ms=%.2f", crop_id, elapsed_ms)
            return {
                "success": False,
                "status": "crop_unconfirmed",
                "validation_state": STATE_CROP_UNCONFIRMED,
                "validation": validation_dict,
                "quota_deducted": False,
                "mode": norm_mode,
                "crop_id": None,
                "crop_name_vi": None,
                "disease_id": None,
                "disease_name_vi": None,
                "model_id": None,
                "model_name": None,
                "confidence": 0.0,
                "confidence_percent": 0.0,
                "prediction": "Chưa xác nhận loại cây trồng",
                "message": "Vui lòng chọn loại cây trồng (Cà phê, Hồ tiêu, Lúa, Cà chua, Ngô, Ớt chuông) trước khi chẩn đoán.",
                "reason": "Hệ thống yêu cầu xác nhận loại cây để định tuyến đến đúng mô hình chuyên biệt, tránh sai lệch bệnh học giữa các loài cây.",
                "supported_crops": list(CANONICAL_CROPS.keys()),
                "inference_time_ms": elapsed_ms,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }

        if not canonical_crop.get("has_disease_model", False):
            elapsed_ms = round((time.perf_counter() - start_ts) * 1000.0, 2)
            unsupported_msg = canonical_crop.get("unsupported_reason") or f"Cây {canonical_crop['name_vi']} hiện chưa có mô hình chẩn đoán bệnh cục bộ trên hệ thống Gari."
            logger.info("[CROP_SCOPE_GATE_STOP] status=UNSUPPORTED_CROP crop=%s elapsed_ms=%.2f", canonical_crop["crop_id"], elapsed_ms)
            return {
                "success": False,
                "status": "unsupported_crop",
                "validation_state": STATE_UNSUPPORTED_CROP,
                "validation": validation_dict,
                "quota_deducted": False,
                "mode": norm_mode,
                "crop": canonical_crop["crop_id"],
                "crop_id": canonical_crop["crop_id"],
                "crop_name": canonical_crop["name_vi"],
                "crop_name_vi": canonical_crop["name_vi"],
                "disease_id": None,
                "disease_name_vi": None,
                "model_id": None,
                "model_name": None,
                "confidence": 0.0,
                "confidence_percent": 0.0,
                "prediction": f"Chưa có mô hình bệnh lý cho cây {canonical_crop['name_vi']}",
                "message": unsupported_msg,
                "reason": unsupported_msg,
                "inference_time_ms": elapsed_ms,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }

        # -------------------------------------------------------------
        # STEP 3 — SPECIALIST MODEL AVAILABILITY CHECK
        # -------------------------------------------------------------
        target_model_dir = canonical_crop.get("model_dir") or canonical_crop.get("disease_model_dir")
        if not target_model_dir:
            elapsed_ms = round((time.perf_counter() - start_ts) * 1000.0, 2)
            return {
                "success": False,
                "status": "model_unavailable",
                "validation_state": STATE_MODEL_UNAVAILABLE,
                "validation": validation_dict,
                "quota_deducted": False,
                "crop_id": canonical_crop["crop_id"],
                "crop_name_vi": canonical_crop["name_vi"],
                "prediction": f"Mô hình chẩn đoán cho cây {canonical_crop['name_vi']} chưa sẵn sàng",
                "message": f"Mô hình chẩn đoán cho cây {canonical_crop['name_vi']} chưa sẵn sàng.",
                "reason": "Mô hình chưa được định nghĩa trong cấu hình.",
                "inference_time_ms": elapsed_ms,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }

        model_file = self.models_dir / target_model_dir / "model.safetensors"
        if not model_file.exists():
            elapsed_ms = round((time.perf_counter() - start_ts) * 1000.0, 2)
            logger.error("[MODEL_UNAVAILABLE] Checkpoint file missing: %s", model_file)
            return {
                "success": False,
                "status": "model_unavailable",
                "validation_state": STATE_MODEL_UNAVAILABLE,
                "validation": validation_dict,
                "quota_deducted": False,
                "crop_id": canonical_crop["crop_id"],
                "crop_name_vi": canonical_crop["name_vi"],
                "disease_id": None,
                "disease_name_vi": None,
                "model_id": target_model_dir,
                "model_name": canonical_crop.get("supported_model"),
                "confidence": 0.0,
                "confidence_percent": 0.0,
                "prediction": f"Mô hình chẩn đoán cho cây {canonical_crop['name_vi']} hiện không khả dụng trên máy chủ",
                "message": f"Mô hình chẩn đoán bệnh cho cây {canonical_crop['name_vi']} ({target_model_dir}) hiện không khả dụng trên máy chủ.",
                "reason": "Thiếu checkpoint trọng số mô hình trên đĩa máy chủ.",
                "inference_time_ms": elapsed_ms,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }

        # -------------------------------------------------------------
        # STEP 4 — CROP MISMATCH VERIFICATION (STEP 6)
        # -------------------------------------------------------------
        crop_verifier = HeuristicCropVerifier()
        verif_res = crop_verifier.verify_crop_match(img, canonical_crop["crop_id"])
        if verif_res.get("verification_status") == "MISMATCH_SUSPECTED":
            elapsed_ms = round((time.perf_counter() - start_ts) * 1000.0, 2)
            return {
                "success": False,
                "status": "crop_mismatch_suspected",
                "validation_state": STATE_CROP_MISMATCH_SUSPECTED,
                "validation": validation_dict,
                "quota_deducted": False,
                "crop_id": canonical_crop["crop_id"],
                "crop_name_vi": canonical_crop["name_vi"],
                "disease_id": None,
                "disease_name_vi": None,
                "model_id": None,
                "model_name": None,
                "confidence": 0.0,
                "confidence_percent": 0.0,
                "prediction": "Nghi vấn ảnh không khớp với loại cây đã chọn",
                "message": verif_res.get("message") or "Ảnh có đặc điểm hình thái không tương đồng với loài cây đã chọn.",
                "reason": "Hệ thống phát hiện mâu thuẫn hình thái giữa ảnh tải lên và loại cây khai báo.",
                "inference_time_ms": elapsed_ms,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }

        # -------------------------------------------------------------
        # STEP 5 — CANONICAL SPECIALIST INFERENCE
        # -------------------------------------------------------------
        if canonical_crop["crop_id"] == "bell_pepper":
            diag_res = self.run_bell_pepper_disease_model(img)
        else:
            diag_res = self.run_crop_disease_model(img, target_model_dir, top_k=top_k)

        elapsed_ms = round((time.perf_counter() - start_ts) * 1000.0, 2)
        loc = diag_res.get("localization") or {}
        is_healthy = "healthy" in diag_res["disease_id"].lower()
        best_class = diag_res["disease_id"]
        conf_val = float(diag_res["disease_score"])
        top_preds = diag_res.get("top_predictions", [])

        # Uncertainty assessment
        margin = (top_preds[0]["confidence"] - top_preds[1]["confidence"]) if len(top_preds) > 1 else 1.0
        is_uncertain = (conf_val < 0.40) or (conf_val < 0.50 and margin < 0.10)

        symptom_profile = get_disease_symptom_profile(best_class)
        symptoms_list = symptom_profile.get("symptoms", ["Có dấu hiệu biến đổi sắc tố hoặc đốm bất thường trên phiến lá."])
        causes_list = symptom_profile.get("causes", ["Mầm bệnh phát triển trong điều kiện ẩm độ cao hoặc lây nhiễm qua vết thương."])
        recommendations_list = get_disease_recommendations(best_class)

        validation_state = STATE_DIAGNOSIS_UNCERTAIN if is_uncertain else STATE_DIAGNOSIS_AVAILABLE
        status_val = "diagnosis_uncertain" if is_uncertain else "OK"

        logger.info(
            "[INFERENCE_COMPLETE] crop=%s model=%s disease=%s confidence=%.4f state=%s total_ms=%.2f",
            canonical_crop["crop_id"], target_model_dir, best_class, conf_val, validation_state, elapsed_ms
        )

        return {
            "success": True,
            "status": status_val,
            "validation_state": validation_state,
            "validation": validation_dict,
            "quota_deducted": True,
            "mode": "canonical_specialist",
            "crop": canonical_crop["crop_id"],
            "crop_id": canonical_crop["crop_id"],
            "crop_name": canonical_crop["name_vi"],
            "crop_name_vi": canonical_crop["name_vi"],
            "crop_score": 1.0,
            "class_id": best_class,
            "prediction": diag_res["disease_name_vi"],
            "disease_id": best_class,
            "disease_name_vi": diag_res["disease_name_vi"],
            "disease_score": conf_val,
            "confidence": conf_val,
            "confidence_percent": round(conf_val * 100, 2),
            "severity": "NORMAL" if is_healthy else ("HIGH" if conf_val > 0.85 else "MEDIUM"),
            "is_healthy": is_healthy,
            "is_uncertain": is_uncertain,
            "top_predictions": top_preds,
            "model_id": diag_res.get("model_id") or f"ConvNeXt-Small ({target_model_dir})",
            "model_name": diag_res.get("model_name") or f"Gari Specialist ConvNeXt ({target_model_dir})",
            "model_arch": diag_res.get("model_arch", "convnext_small"),
            "inference_time_ms": elapsed_ms,
            "localization_type": "gradcam",
            "localization_status": loc.get("status", "unavailable"),
            "localization_message_vi": loc.get("message_vi"),
            "has_attention_map": bool(loc.get("has_attention_map")),
            "overlay_image_url": loc.get("overlay_image_url"),
            "attention_image_url": loc.get("attention_image_url"),
            "regions": loc.get("regions", []),
            "symptoms": symptoms_list,
            "causes": causes_list,
            "recommendations": recommendations_list,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }\n\n'''

new_content = content[:idx1] + replacement + content[idx2:]
engine_path.write_text(new_content, encoding="utf-8")
print("SUCCESS: gari_inference_engine.py patched successfully!")
