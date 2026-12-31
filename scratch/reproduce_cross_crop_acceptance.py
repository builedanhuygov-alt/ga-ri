import io
import sys
import json
import sqlite3
import torch
from pathlib import Path
from PIL import Image

WORKSPACE_DIR = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(WORKSPACE_DIR))

import gari_inference_engine
import gari_crop_registry
import gari_quota
import gari_idempotency
from fastapi.testclient import TestClient

def reproduce_cross_crop():
    print("=" * 80)
    print("TASK 1 — REPRODUCTION OF CROSS-CROP FALSE ACCEPTANCE (CT-01 & CT-04)")
    print("=" * 80)

    # 1. Setup isolated test database
    test_db = WORKSPACE_DIR / "database" / "_reproduce_cross_crop.db"
    if test_db.exists():
        test_db.unlink()
    gari_idempotency.init_idempotency_database(str(test_db))
    
    with sqlite3.connect(str(test_db)) as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS user_quotas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_identifier TEXT UNIQUE NOT NULL,
            user_id INTEGER,
            used_count INTEGER NOT NULL DEFAULT 0,
            quota_limit INTEGER NOT NULL DEFAULT 5,
            cycle_start TEXT,
            cycle_end TEXT,
            is_vip INTEGER NOT NULL DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            last_used_at TEXT
        );
        CREATE TABLE IF NOT EXISTS diagnoses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER DEFAULT 1,
            farm_id INTEGER,
            plot_id INTEGER,
            farm_plot_id INTEGER,
            organization_id INTEGER,
            farm_name TEXT,
            crop_id TEXT NOT NULL,
            crop_name TEXT NOT NULL,
            image_path TEXT,
            image_preview TEXT,
            predicted_disease TEXT NOT NULL,
            disease_name_vi TEXT,
            confidence REAL NOT NULL,
            confidence_percent REAL,
            severity TEXT DEFAULT 'MEDIUM',
            top_predictions_json TEXT,
            model_name TEXT,
            model_arch TEXT,
            model_version TEXT DEFAULT '2026.1',
            diagnosis_status TEXT DEFAULT 'diagnosed',
            monitoring_status TEXT DEFAULT 'open',
            monitoring_notes TEXT,
            consent_store_image BOOLEAN DEFAULT 0,
            inference_time_ms REAL,
            device TEXT,
            user_notes TEXT,
            treatment_status TEXT DEFAULT 'pending',
            is_verified_by_expert BOOLEAN DEFAULT 0,
            attention_path TEXT,
            overlay_path TEXT,
            regions_json TEXT,
            growth_stage TEXT,
            user_symptoms TEXT,
            field_conditions TEXT,
            image_references_json TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        """)
        test_client = "reproduce_farmer_001"
        conn.execute("INSERT INTO user_quotas (client_identifier, used_count, quota_limit) VALUES (?, 0, 5)", (test_client,))
        conn.commit()

    engine = gari_inference_engine.GariInferenceEngine()

    # Define test cases
    test_cases = [
        {
            "id": "CT-01",
            "img_path": WORKSPACE_DIR / "data" / "field_dataset" / "images" / "field_1793374087037_1a78f2_coffee.jpg",
            "ground_truth": "Coffea canephora/arabica (Coffee leaf)",
            "declared_crop": "tomato",
            "target_model_dir": "Tomato"
        },
        {
            "id": "CT-04",
            "img_path": WORKSPACE_DIR / "test_fixtures_colab" / "tomato_early_blight.jpg",
            "ground_truth": "Solanum lycopersicum (Tomato leaf with Early Blight)",
            "declared_crop": "black_pepper",
            "target_model_dir": "Black_Pepper"
        }
    ]

    from api_server import app
    client = TestClient(app)

    results = []

    for tc in test_cases:
        print(f"\n--- Running Reproduction for {tc['id']}: {tc['ground_truth']} -> Declared as {tc['declared_crop']} ---")
        img = Image.open(tc["img_path"]).convert("RGB")
        
        # 1. Raw Specialist Model Evaluation
        entry = engine.get_model_entry(tc["target_model_dir"])
        net, _ = engine.load_model(tc["target_model_dir"])
        tensor = entry.preprocess(img).to(engine.device)
        with torch.no_grad():
            out = net(tensor)
            logits = out.logits if hasattr(out, "logits") else out
            logits_vec = logits[0]
            probs_vec = torch.softmax(logits_vec, dim=0)
            energy = -torch.logsumexp(logits_vec, dim=0).item()

        top_prob, top_idx = torch.max(probs_vec, dim=0)
        predicted_class = entry.classes[top_idx.item()]
        
        # 2. Check quota before API call
        with sqlite3.connect(str(test_db)) as conn:
            q_before = conn.execute("SELECT used_count, quota_limit FROM user_quotas WHERE client_identifier = ?", (test_client,)).fetchone()
        
        # 3. Call engine.predict directly
        res_engine = engine.predict(img, crop_id=tc["declared_crop"])

        # 4. Call API Endpoint /api/plant/diagnose
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        buf.seek(0)
        
        # Provide headers with client identifier
        headers = {
            "X-Client-Identifier": test_client,
            "X-Idempotency-Key": f"reproduce_{tc['id']}_001"
        }
        resp = client.post(
            "/api/plant/diagnose",
            data={"crop": tc["declared_crop"]},
            files={"image": ("test.jpg", buf.getvalue(), "image/jpeg")},
            headers=headers
        )
        api_data = resp.json() if resp.status_code == 200 else {"error": resp.text, "status_code": resp.status_code}

        # 5. Check quota after API call
        with sqlite3.connect(str(test_db)) as conn:
            q_after = conn.execute("SELECT used_count, quota_limit FROM user_quotas WHERE client_identifier = ?", (test_client,)).fetchone()

        record = {
            "test_id": tc["id"],
            "image": str(tc["img_path"].name),
            "ground_truth": tc["ground_truth"],
            "declared_crop": tc["declared_crop"],
            "model_invoked": tc["target_model_dir"],
            "raw_logits": [round(l.item(), 4) for l in logits_vec],
            "classes": entry.classes,
            "predicted_class": predicted_class,
            "top_logit": round(logits_vec[top_idx.item()].item(), 4),
            "softmax_confidence": round(top_prob.item() * 100, 2),
            "energy_score": round(energy, 4),
            "engine_result": {
                "success": res_engine.get("success"),
                "status": res_engine.get("status"),
                "validation_state": res_engine.get("validation_state"),
                "quota_deducted": res_engine.get("quota_deducted"),
                "disease_id": res_engine.get("disease_id"),
                "confidence": res_engine.get("confidence")
            },
            "api_result": {
                "http_status": resp.status_code,
                "success": api_data.get("success"),
                "status": api_data.get("status"),
                "validation_state": api_data.get("validation_state"),
                "diagnosis_status": api_data.get("diagnosis_status"),
                "quota_deducted": api_data.get("quota_deducted")
            },
            "quota_before": q_before[0],
            "quota_after": q_after[0]
        }
        results.append(record)
        print(f"  Predicted Disease: {predicted_class}")
        print(f"  Top Logit: {record['top_logit']} | Softmax: {record['softmax_confidence']}% | Energy: {record['energy_score']}")
        print(f"  Engine Validation State: {res_engine.get('validation_state')} (success={res_engine.get('success')})")
        print(f"  API Validation State: {api_data.get('validation_state')} (http={resp.status_code})")
        print(f"  Quota Before: {q_before[0]}, Quota After: {q_after[0]}")

    out_file = WORKSPACE_DIR / "scratch" / "reproduction_cross_crop_results.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\n[DONE] Saved reproduction evidence to {out_file}")

if __name__ == "__main__":
    reproduce_cross_crop()
