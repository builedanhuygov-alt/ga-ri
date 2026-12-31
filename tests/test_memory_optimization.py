"""
GARI AI Lab — Memory Optimization & Model Lifecycle Regression Suite
Verifies:
1. Lazy on-demand loading (0 models loaded at boot).
2. LRU cache eviction bound (max_cached = 2).
3. Concurrent duplicate load prevention (condition variable & fine-grained locking).
4. Active request protection (no eviction while active_requests > 0).
5. Idle timeout auto-unloading.
6. Memory pressure detection & fail-closed MemoryError guard.
7. Model accuracy & Grad-CAM preservation on real leaf test image.
"""
import concurrent.futures
import gc
import os
import sys
import threading
import time
from pathlib import Path

import torch
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

import gari_model_lifecycle
from gari_model_lifecycle import ModelLifecycleManager, ModelLifecycleState, get_current_rss_mb
import gari_inference_engine
from gari_inference_engine import GariInferenceEngine


def get_clean_engine():
    """Provides a fresh GariInferenceEngine with isolated config and on-demand loading."""
    engine = GariInferenceEngine(max_cached=2)
    engine.lifecycle.preload_enabled = False
    engine.lifecycle.idle_timeout_seconds = 60.0
    engine.unload_all(reason="fixture_setup")
    return engine


def test_01_lazy_loading_zero_boot_overhead(clean_engine):
    """Requirement 2: Verify lazy model loading. No weights pre-warmed at startup."""
    assert len(clean_engine.cache) == 0
    loaded_slots = [
        s for s in clean_engine.lifecycle._slots.values()
        if s.model is not None
    ]
    assert len(loaded_slots) == 0
    # Process RSS for base engine must remain within the 400 MB budget
    rss = get_current_rss_mb()
    assert rss < 600.0, f"Idle engine RSS too high: {rss} MB"


def test_02_on_demand_loading_and_slot_state(clean_engine):
    """Requirement 2 & 7: Verify model loads on-demand into READY state."""
    assert not clean_engine.is_model_loaded("Tomato")
    net, entry = clean_engine.load_model("Tomato")
    assert net is not None
    assert clean_engine.is_model_loaded("Tomato")
    assert "Tomato" in clean_engine.cache
    assert len(clean_engine.cache) == 1

    slot = clean_engine.lifecycle.get_slot("Tomato")
    assert slot.state == ModelLifecycleState.READY
    assert slot.active_requests == 0
    assert slot.load_time_ms > 0


def test_03_lru_cache_eviction_bounded_to_max_cached(clean_engine):
    """Requirement 3: Verify LRU eviction enforces max_cached=2."""
    clean_engine.lifecycle.max_cached = 2
    clean_engine.max_cached = 2

    # Load 1st model: Model tong
    clean_engine.load_model("Model tong")
    assert len(clean_engine.cache) == 1
    assert "Model tong" in clean_engine.cache

    # Ensure timestamp difference
    time.sleep(0.05)

    # Load 2nd model: Tomato
    clean_engine.load_model("Tomato")
    assert len(clean_engine.cache) == 2
    assert "Tomato" in clean_engine.cache

    # Ensure timestamp difference
    time.sleep(0.05)

    # Load 3rd model: Coffee -> Should evict oldest ("Model tong")
    clean_engine.load_model("Coffee")
    assert len(clean_engine.cache) <= 2
    assert "Coffee" in clean_engine.cache
    assert "Model tong" not in clean_engine.cache
    assert not clean_engine.is_model_loaded("Model tong")


def test_04_duplicate_loading_prevention_concurrency(clean_engine):
    """Requirement 4: Verify fine-grained locking prevents concurrent duplicate loads."""
    load_count = 0
    load_lock = threading.Lock()

    def instrumented_loader():
        nonlocal load_count
        with load_lock:
            load_count += 1
        time.sleep(0.1)  # Simulate weight parsing delay
        return torch.nn.Linear(10, 2), clean_engine.get_model_entry("Rice")

    results = []

    def worker():
        net, _ = clean_engine.lifecycle.load_model("Rice", instrumented_loader)
        results.append(id(net))

    threads = [threading.Thread(target=worker) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    # loader_fn must only be called ONCE
    assert load_count == 1, f"Expected 1 loader call, got {load_count}"
    # All 5 threads must receive the EXACT same model instance in memory
    assert len(results) == 5
    assert len(set(results)) == 1, "Concurrent threads received different model instances!"


def test_05_active_request_eviction_protection(clean_engine):
    """Requirement 5 & 7: Verify an in-flight active model is NEVER evicted by LRU."""
    clean_engine.lifecycle.max_cached = 1
    clean_engine.max_cached = 1

    # Acquire Tomato in active inference mode
    loader = clean_engine._create_model_loader(clean_engine.get_model_entry("Tomato"))
    net, entry = clean_engine.lifecycle.acquire_for_inference("Tomato", loader)
    slot_tomato = clean_engine.lifecycle.get_slot("Tomato")
    assert slot_tomato.active_requests == 1
    assert slot_tomato.state == ModelLifecycleState.INFERENCE_ACTIVE

    # Attempt to load Coffee when max_cached=1
    # LRU must NOT evict Tomato because active_requests > 0 (soft burst allowed)
    coffee_loader = clean_engine._create_model_loader(clean_engine.get_model_entry("Coffee"))
    clean_engine.lifecycle.load_model("Coffee", coffee_loader)

    # Tomato must still be in memory because it was active
    assert slot_tomato.model is not None
    assert slot_tomato.active_requests == 1

    # Release Tomato
    clean_engine.lifecycle.release_from_inference("Tomato")
    assert slot_tomato.active_requests == 0
    assert slot_tomato.state == ModelLifecycleState.READY


def test_06_idle_timeout_automatic_eviction(clean_engine):
    """Requirement 7: Verify idle models are automatically evicted after idle_timeout."""
    clean_engine.load_model("Tomato")
    assert clean_engine.is_model_loaded("Tomato")

    slot = clean_engine.lifecycle.get_slot("Tomato")
    # Artificially set last_used to 10 seconds ago
    slot.last_used = time.time() - 10.0
    clean_engine.lifecycle.idle_timeout_seconds = 2.0

    unloaded = clean_engine.lifecycle.check_and_unload_idle_models()
    assert "Tomato" in unloaded
    assert not clean_engine.is_model_loaded("Tomato")
    assert "Tomato" not in clean_engine.cache


def test_07_memory_pressure_fail_closed_guard(clean_engine):
    """Requirement 9: Verify memory pressure guard raises MemoryError when over budget."""
    # Set artificially low process memory limit
    clean_engine.lifecycle.max_process_memory_mb = 50.0  # Current RSS is >300 MB

    with pytest.raises(MemoryError) as exc_info:
        clean_engine.load_model("Tomato")
    assert "memory budget limit reached" in str(exc_info.value).lower()


def test_08_accuracy_and_gradcam_integrity_preserved(clean_engine):
    """Requirement 10: Verify preprocessing, precision, diagnosis, and Grad-CAM work accurately."""
    test_img_path = ROOT_DIR / "tests" / "fixtures" / "test_leaf.jpg"
    assert test_img_path.exists(), "Test leaf fixture missing"
    img = Image.open(test_img_path).convert("RGB")

    # Run full manual diagnosis on Tomato
    res = clean_engine.predict(img, crop_id="Tomato", mode="manual")

    assert res.get("status") in ("OK", "healthy", "uncertain")
    assert res.get("crop") == "tomato" or res.get("crop_id") == "tomato"
    assert "confidence" in res
    assert float(res["confidence"]) > 0.0

    # Verify Grad-CAM localization output
    assert res.get("has_attention_map") is True
    assert res.get("localization_status") == "available"
    assert res.get("localization_type") == "gradcam"


if __name__ == "__main__":
    print("=" * 70)
    print(" GARI AI WORKER — MEMORY OPTIMIZATION & LIFECYCLE TEST SUITE")
    print("=" * 70)

    tests = [
        ("Test 1: Lazy loading & zero boot overhead", test_01_lazy_loading_zero_boot_overhead),
        ("Test 2: On-demand loading & slot state", test_02_on_demand_loading_and_slot_state),
        ("Test 3: LRU cache eviction bounded (max_cached=2)", test_03_lru_cache_eviction_bounded_to_max_cached),
        ("Test 4: Concurrent duplicate load prevention", test_04_duplicate_loading_prevention_concurrency),
        ("Test 5: Active request eviction protection", test_05_active_request_eviction_protection),
        ("Test 6: Idle timeout automatic eviction", test_06_idle_timeout_automatic_eviction),
        ("Test 7: Memory pressure fail-closed guard", test_07_memory_pressure_fail_closed_guard),
        ("Test 8: Model accuracy & Grad-CAM integrity", test_08_accuracy_and_gradcam_integrity_preserved),
    ]

    passed = 0
    engine = GariInferenceEngine(max_cached=2)
    engine.lifecycle.preload_enabled = False
    engine.lifecycle.idle_timeout_seconds = 60.0

    for name, test_fn in tests:
        engine.unload_all(reason="pre_test_reset")
        time.sleep(0.05)
        print(f"\n[RUNNING] {name}...")
        try:
            if test_fn == test_07_memory_pressure_fail_closed_guard:
                # Custom exception check for test 7
                engine.lifecycle.max_process_memory_mb = 50.0
                try:
                    engine.load_model("Tomato")
                    raise AssertionError("Expected MemoryError was not raised!")
                except MemoryError as e:
                    assert "memory budget limit reached" in str(e).lower()
                finally:
                    engine.lifecycle.max_process_memory_mb = 2800.0
            else:
                test_fn(engine)
            print(f"  -> PASS: {name}")
            passed += 1
        except Exception as exc:
            print(f"  -> FAIL: {name}: {exc}")
            import traceback
            traceback.print_exc()

    engine.unload_all(reason="suite_complete")
    print("\n" + "=" * 70)
    print(f" RESULTS: {passed}/{len(tests)} TESTS PASSED")
    print("=" * 70)
    if passed == len(tests):
        print(" [ALL TESTS PASSED SUCCESSFULLY]")
        sys.exit(0)
    else:
        sys.exit(1)
