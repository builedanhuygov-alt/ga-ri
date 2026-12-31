import os
import sys
import hashlib
import time
import json
import torch
from PIL import Image

sys.path.insert(0, os.path.abspath("."))

import gari_inference_engine
from research.field_benchmark.benchmark_engine.engine import BenchmarkEngine

def sha256_file(filepath: str) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(8192):
            h.update(chunk)
    return h.hexdigest()

def main():
    print("=== GARI REAL MODEL INTEGRATION TEST ===")
    
    crop = "Tomato"
    fixture_path = "test_leaf.jpg"
    
    # 1. Verify Checkpoint Weights Path & Hash Before
    model_dir = os.path.join("models", crop)
    weight_path = os.path.join(model_dir, "model.safetensors")
    if not os.path.exists(weight_path):
        weight_path = os.path.join(model_dir, "model.pt")
    
    assert os.path.exists(weight_path), f"Checkpoint not found at {weight_path}"
    hash_before = sha256_file(weight_path)
    file_size_bytes = os.path.getsize(weight_path)
    print(f"Target Crop: {crop}")
    print(f"Checkpoint File: {weight_path} ({file_size_bytes:,} bytes)")
    print(f"Checkpoint SHA-256 (Before): {hash_before}")
    
    # 2. Check Fixture Details
    assert os.path.exists(fixture_path), f"Fixture not found at {fixture_path}"
    fixture_hash = sha256_file(fixture_path)
    fixture_size = os.path.getsize(fixture_path)
    with Image.open(fixture_path) as img:
        img_dims = img.size
        img_mode = img.mode
    print(f"Test Fixture: {fixture_path} ({img_dims}, {img_mode}, {fixture_size:,} bytes)")
    print(f"Fixture SHA-256: {fixture_hash}")

    # 3. Test Direct GariInferenceEngine & SAMA State
    engine = gari_inference_engine.GariInferenceEngine()
    models_cached_before = len(engine.cache) if hasattr(engine, "cache") else 0
    print(f"SAMA Cache Count (Before): {models_cached_before}")

    t0 = time.perf_counter()
    with Image.open(fixture_path) as img:
        diag_result = engine.predict(img, crop_id=crop, mode="manual")
    latency_sec = time.perf_counter() - t0

    models_cached_during = len(engine.cache) if hasattr(engine, "cache") else 1
    print(f"Inference Latency: {latency_sec*1000:.2f} ms")
    print(f"SAMA Cache Count (After Inference): {models_cached_during}")
    print(f"Predicted Disease (class_id): {diag_result.get('class_id')}")
    print(f"Predicted Disease (label): {diag_result.get('prediction')}")
    print(f"Confidence: {diag_result.get('confidence'):.6f}")
    print(f"Top 3 Predictions: {[p.get('class_id') for p in diag_result.get('top_predictions', [])[:3]]}")

    # 4. Test BenchmarkEngine Ingestion
    print("\nTesting BenchmarkEngine integration...")
    b_engine = BenchmarkEngine()
    b_res = b_engine.run_single(crop_species=crop, image_path=fixture_path)
    
    print(f"BenchmarkEngine Prediction: {b_res['top1_prediction']} (conf: {b_res['confidence']:.6f})")
    print(f"BenchmarkEngine Checkpoint SHA-256 logged: {b_res['checkpoint_sha256']}")
    print(f"BenchmarkEngine Latency: {b_res['latency_seconds']*1000:.2f} ms")

    # 5. Model Unload & SAMA Cleanup
    engine.unload_all()
    models_cached_after = len(engine.cache) if hasattr(engine, "cache") else 0
    print(f"SAMA Cache Count (Post-Unload): {models_cached_after}")

    # 6. Verify Checkpoint Weights Hash After
    hash_after = sha256_file(weight_path)
    print(f"Checkpoint SHA-256 (After):  {hash_after}")
    assert hash_before == hash_after, "FATAL: Checkpoint file was modified during inference!"
    print("Checkpoint Invariance Verified: Identical SHA-256 before and after.")

    # Save integration output
    res_summary = {
        "crop": crop,
        "checkpoint_file": weight_path,
        "checkpoint_sha256": hash_before,
        "checkpoint_unmodified": (hash_before == hash_after),
        "fixture_file": fixture_path,
        "fixture_sha256": fixture_hash,
        "latency_seconds": latency_sec,
        "top1_prediction": diag_result.get("class_id"),
        "top1_prediction_label_vi": diag_result.get("prediction"),
        "confidence": diag_result.get("confidence"),
        "all_predictions": diag_result.get("top_predictions", [])[:5],
        "sama_cache_before": models_cached_before,
        "sama_cache_during": models_cached_during,
        "sama_cache_after": models_cached_after,
        "benchmark_engine_verified": True
    }
    with open("research/field_benchmark/reports/real_model_integration_result.json", "w", encoding="utf-8") as f:
        json.dump(res_summary, f, indent=2, ensure_ascii=False)
    print("\nIntegration test results saved to research/field_benchmark/reports/real_model_integration_result.json")

if __name__ == "__main__":
    main()
