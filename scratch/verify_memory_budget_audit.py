import sys
sys.path.insert(0, ".")
import os
import gc
import json
import time
import psutil
from pathlib import Path
from PIL import Image
import torch
import torchvision.transforms as T

from gari_inference_engine import GariInferenceEngine
from gari_model_lifecycle import get_current_rss_mb, get_gari_process_tree_memory_mb
from gari_visual_localization import generate_visual_localization_bundle

process = psutil.Process(os.getpid())

def measure_rss():
    gc.collect()
    return process.memory_info().rss / (1024 * 1024)

# 1. Idle RSS
idle_rss = measure_rss()
idle_tree_rss = get_gari_process_tree_memory_mb()

engine = GariInferenceEngine()
engine_init_rss = measure_rss()

# 2. Load model (Tomato)
net, slot = engine.load_model("Tomato")
loaded_rss = measure_rss()

# 3. Single inference
img_path = "tests/fixtures/test_leaf.jpg"
img = Image.open(img_path).convert("RGB")
entry = engine.get_model_entry("Tomato")

mean = getattr(entry, "mean", [0.485, 0.456, 0.406])
std = getattr(entry, "std", [0.229, 0.224, 0.225])
size = getattr(entry, "image_size", 224)
transform = T.Compose([
    T.Resize((size, size)),
    T.ToTensor(),
    T.Normalize(mean=mean, std=std)
])
tensor = transform(img).unsqueeze(0).to(engine.device)

with torch.no_grad():
    _ = net(tensor)
post_infer_rss = measure_rss()

# 4. Grad-CAM execution
gradcam_out_dir = Path("scratch/gradcam_test")
gradcam_out_dir.mkdir(exist_ok=True)
gradcam_bundle = generate_visual_localization_bundle(
    net=net,
    entry=entry,
    image=img,
    output_dir=gradcam_out_dir,
    file_prefix="test_tomato",
    target_class_idx=0,
    device=engine.device
)
gradcam_rss = measure_rss()

# 5. Multiple inferences (20 runs drift test)
rss_samples = []
for i in range(20):
    with torch.no_grad():
        _ = net(tensor)
    rss_samples.append(measure_rss())

drift_20_runs = rss_samples[-1] - rss_samples[0]

# 6. Model eviction
engine.unload_model("Tomato")
del net
gc.collect()
time.sleep(0.5)
post_unload_rss = measure_rss()

# 7. Total process tree assessment
tree_processes = []
try:
    for child in process.children(recursive=True):
        tree_processes.append({
            "pid": child.pid,
            "name": child.name(),
            "rss_mb": child.memory_info().rss / (1024 * 1024)
        })
except Exception:
    pass

memory_audit = {
    "idle_worker_rss_mb": idle_rss,
    "idle_tree_rss_mb": idle_tree_rss,
    "engine_init_rss_mb": engine_init_rss,
    "single_model_loaded_rss_mb": loaded_rss,
    "post_inference_rss_mb": post_infer_rss,
    "post_gradcam_rss_mb": gradcam_rss,
    "drift_over_20_inferences_mb": drift_20_runs,
    "post_eviction_rss_mb": post_unload_rss,
    "memory_recovered_mb": loaded_rss - post_unload_rss,
    "admission_guard_threshold_mb": 2600.0,
    "hard_system_budget_mb": 3000.0,
    "budget_margin_under_admission_guard_mb": 2600.0 - gradcam_rss,
    "budget_margin_under_3gb_ceiling_mb": 3000.0 - gradcam_rss,
    "operating_system_enforcement": "HARD CAP NOT IMPLEMENTED",
    "enforcement_type": "Application-level admission guard & active LRU eviction",
    "tree_children": tree_processes
}

out_path = Path("GARI_FINAL_ACCEPTANCE_AUDIT/evidence/memory_audit_results.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(memory_audit, f, indent=2)

print(f"Memory audit complete. Peak RSS: {gradcam_rss:.1f} MB. Reclaimed: {memory_audit['memory_recovered_mb']:.1f} MB. Saved to {out_path}")
engine.unload_all()
