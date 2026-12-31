"""
GARI AI Lab - RAM Profiling Script
Measures exact resident set size (RSS) per component:
1. Base runtime (Python, PyTorch, timm, transformers, FastAPI)
2. Engine discovery (51 model metadata without loading weights)
3. Model weight loading (ViT vs ConvNeXt)
4. Forward pass inference
5. Grad-CAM visual attention generation
6. Multi-iteration memory stability (leak check)
7. LRU cache eviction and unloading
"""
import gc
import os
import sys
import time
from pathlib import Path

# Force CPU device for accurate laptop baseline profiling
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["APP_ENV"] = "test"
os.environ["MODEL_PRELOAD_ENABLED"] = "false"
os.environ["MAX_CACHED_MODELS"] = "2"
os.environ["MODEL_IDLE_TIMEOUT_SECONDS"] = "5"

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

import psutil
from PIL import Image

def get_rss_mb() -> float:
    gc.collect()
    proc = psutil.Process()
    return round(proc.memory_info().rss / (1024.0 * 1024.0), 2)

def print_step(name: str, rss: float, delta: float = 0.0, extra: str = ""):
    delta_str = f"(+{delta:+.2f} MB)" if delta != 0 else ""
    extra_str = f" | {extra}" if extra else ""
    print(f"[{name:<35}] RSS: {rss:>8.2f} MB {delta_str:<14} {extra_str}")

def main():
    print("=" * 75)
    print(" GARI AI WORKER — COMPONENT RAM PROFILE")
    print("=" * 75)

    base_rss = get_rss_mb()
    print_step("Python Minimal Baseline", base_rss)

    # Step 1: Import Core ML Libraries
    t0 = time.perf_counter()
    import torch
    import timm
    from safetensors.torch import load_file
    import transformers
    ml_rss = get_rss_mb()
    print_step("PyTorch + Timm + Transformers", ml_rss, ml_rss - base_rss, f"load time: {(time.perf_counter() - t0)*1000:.1f}ms")

    # Step 2: Import Gari Modules
    t0 = time.perf_counter()
    import gari_config
    import gari_model_lifecycle
    import gari_inference_engine
    from gari_visual_localization import compute_gradcam, generate_visual_localization_bundle
    gari_import_rss = get_rss_mb()
    print_step("Gari Modules Imported", gari_import_rss, gari_import_rss - ml_rss, f"load time: {(time.perf_counter() - t0)*1000:.1f}ms")

    # Step 3: Instantiate Engine with on-demand mode (0 models loaded)
    engine = gari_inference_engine.GariInferenceEngine(max_cached=2)
    engine_init_rss = get_rss_mb()
    print_step("Engine Discovered (0 weights)", engine_init_rss, engine_init_rss - gari_import_rss, f"{len(engine.registry)} models registered")

    # Step 4: Load Test Image
    img_path = ROOT_DIR / "tests" / "fixtures" / "test_leaf.jpg"
    test_img = Image.open(img_path).convert("RGB")
    img_rss = get_rss_mb()
    print_step("Test Leaf Image Loaded", img_rss, img_rss - engine_init_rss, f"size: {test_img.size}")

    # Step 5: Load ViT Global Model ("Model tong")
    t0 = time.perf_counter()
    vit_net, vit_entry = engine.load_model("Model tong")
    vit_load_rss = get_rss_mb()
    print_step("Model tong Loaded (ViT)", vit_load_rss, vit_load_rss - img_rss, f"load time: {(time.perf_counter() - t0)*1000:.1f}ms, cached={len(engine.cache)}")

    # Step 6: Forward Pass on ViT
    t0 = time.perf_counter()
    tensor_vit = vit_entry.preprocess(test_img).to(engine.device)
    with torch.no_grad():
        out_vit = vit_net(tensor_vit)
        logits_vit = out_vit.logits if hasattr(out_vit, "logits") else out_vit
        probs_vit = torch.softmax(logits_vit, dim=1)
    del tensor_vit, out_vit, logits_vit, probs_vit
    vit_infer_rss = get_rss_mb()
    print_step("ViT Forward Inference", vit_infer_rss, vit_infer_rss - vit_load_rss, f"infer time: {(time.perf_counter() - t0)*1000:.1f}ms")

    # Step 7: Load ConvNeXt Primary Model ("Tomato")
    t0 = time.perf_counter()
    tomato_net, tomato_entry = engine.load_model("Tomato")
    tomato_load_rss = get_rss_mb()
    print_step("Tomato Loaded (ConvNeXt)", tomato_load_rss, tomato_load_rss - vit_infer_rss, f"load time: {(time.perf_counter() - t0)*1000:.1f}ms, cached={len(engine.cache)}")

    # Step 8: Forward Pass on ConvNeXt
    t0 = time.perf_counter()
    tensor_tomato = tomato_entry.preprocess(test_img).to(engine.device)
    with torch.no_grad():
        logits_tomato = tomato_net(tensor_tomato)
        probs_tomato = torch.softmax(logits_tomato, dim=1)
    del tensor_tomato, logits_tomato, probs_tomato
    tomato_infer_rss = get_rss_mb()
    print_step("ConvNeXt Forward Inference", tomato_infer_rss, tomato_infer_rss - tomato_load_rss, f"infer time: {(time.perf_counter() - t0)*1000:.1f}ms")

    # Step 9: Grad-CAM Computation on Tomato
    t0 = time.perf_counter()
    cam, cam_overlay = compute_gradcam(tomato_net, tomato_entry, test_img, target_class_idx=0, device=engine.device)
    del cam, cam_overlay
    gradcam_rss = get_rss_mb()
    print_step("Grad-CAM Generation Peak", gradcam_rss, gradcam_rss - tomato_infer_rss, f"gradcam time: {(time.perf_counter() - t0)*1000:.1f}ms")

    # Step 10: Full Diagnosis Pipeline (detectors + disease + Grad-CAM)
    t0 = time.perf_counter()
    diag_res = engine.predict(test_img, crop_id="Tomato", mode="manual")
    full_diag_rss = get_rss_mb()
    print_step("Full Diagnosis Pipeline", full_diag_rss, full_diag_rss - gradcam_rss, f"time: {(time.perf_counter() - t0)*1000:.1f}ms, status={diag_res.get('status')}")

    # Step 11: Memory Stability - 10 Consecutive Inferences (Leak Check)
    print("\n--- Running 10 Consecutive Inferences (Memory Leak Check) ---")
    rss_history = []
    for i in range(10):
        t_iter = time.perf_counter()
        _ = engine.predict(test_img, crop_id="Tomato", mode="manual")
        r = get_rss_mb()
        rss_history.append(r)
        print(f"  Iteration {i+1:2d}: RSS = {r:.2f} MB ({(time.perf_counter() - t_iter)*1000:.1f} ms)")
    leak_delta = rss_history[-1] - rss_history[0]
    print(f"  Net drift across 10 runs: {leak_delta:+.2f} MB")

    # Step 12: Load 3rd Model ("Coffee") to trigger LRU eviction (max_cached = 2)
    print("\n--- LRU Eviction Test (max_cached = 2) ---")
    pre_lru_cached = list(engine.cache.keys())
    print(f"  Cached before loading Coffee: {pre_lru_cached}")
    t0 = time.perf_counter()
    coffee_net, coffee_entry = engine.load_model("Coffee")
    post_lru_cached = list(engine.cache.keys())
    lru_rss = get_rss_mb()
    print_step("Coffee Loaded (LRU triggered)", lru_rss, lru_rss - rss_history[-1], f"cached now: {post_lru_cached}")

    # Step 13: Unload All Models & Reclaim Memory
    print("\n--- Explicit Unload All & Garbage Collection ---")
    unloaded_count = engine.unload_all(reason="profiling_cleanup")
    post_unload_rss = get_rss_mb()
    print_step(f"Unloaded {unloaded_count} Models", post_unload_rss, post_unload_rss - lru_rss)

    print("\n" + "=" * 75)
    print(f" PROFILE SUMMARY:")
    print(f"   Initial Idle (FastAPI + PyTorch): {engine_init_rss:.2f} MB")
    print(f"   Single Model Loaded (ViT):        {vit_load_rss:.2f} MB (+{vit_load_rss - engine_init_rss:.2f} MB)")
    print(f"   Dual Models Loaded (ViT+ConvNeXt):{tomato_load_rss:.2f} MB (+{tomato_load_rss - engine_init_rss:.2f} MB)")
    print(f"   Peak During Diagnosis + Grad-CAM: {full_diag_rss:.2f} MB")
    print(f"   Post-Unload RSS:                  {post_unload_rss:.2f} MB")
    print(f"   Total Memory Budget:              3000.00 MB")
    print(f"   Peak Budget Headroom:             {3000.00 - full_diag_rss:.2f} MB ({(full_diag_rss / 3000.00)*100:.1f}% utilized)")
    print("=" * 75)

if __name__ == "__main__":
    main()
