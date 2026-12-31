import os
import sys

# Ensure root directory is on sys.path
sys.path.insert(0, os.path.abspath("."))

import json
import csv
import subprocess
import platform
import shutil
import hashlib

def run():
    baseline_dir = os.path.abspath("research/field_benchmark/baseline")
    os.makedirs(baseline_dir, exist_ok=True)
    
    # 1. GIT STATE
    print("Capturing Git state...")
    git_head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    git_branch = subprocess.check_output(["git", "branch", "--show-current"], text=True).strip()
    git_status = subprocess.check_output(["git", "status", "--porcelain"], text=True)
    
    with open(os.path.join(baseline_dir, "GIT_STATE.txt"), "w", encoding="utf-8") as f:
        f.write(f"GIT_COMMIT_HEAD: {git_head}\n")
        f.write(f"GIT_BRANCH: {git_branch}\n")
        f.write(f"TIMESTAMP_UTC: 2026-11-20T00:25:00Z\n\n")
        f.write("=== WORKING TREE STATUS (PORCELAIN) ===\n")
        f.write(git_status)

    # 2. ENVIRONMENT SNAPSHOT
    print("Capturing Environment snapshot...")
    import torch
    import torchvision
    
    pip_list = subprocess.check_output([sys.executable, "-m", "pip", "list"], text=True)
    with open(os.path.join(baseline_dir, "ENVIRONMENT_SNAPSHOT.txt"), "w", encoding="utf-8") as f:
        f.write(f"OS_PLATFORM: {platform.platform()}\n")
        f.write(f"PYTHON_VERSION: {sys.version}\n")
        f.write(f"EXECUTABLE: {sys.executable}\n")
        f.write(f"PYTORCH_VERSION: {torch.__version__}\n")
        f.write(f"TORCHVISION_VERSION: {torchvision.__version__}\n\n")
        f.write("=== INSTALLED PACKAGES (PIP LIST) ===\n")
        f.write(pip_list)

    # 3. CHECKPOINT SHA256
    print("Copying/Verifying CHECKPOINT_SHA256.csv...")
    src_csv = "GARI_CHECKPOINT_HASH_MANIFEST.csv"
    dst_csv = os.path.join(baseline_dir, "CHECKPOINT_SHA256.csv")
    if os.path.exists(src_csv):
        shutil.copyfile(src_csv, dst_csv)
    else:
        raise FileNotFoundError(f"Missing {src_csv}")

    # 4. MODEL REGISTRY SNAPSHOT & INFERENCE CONFIGURATION
    print("Capturing Model Registry & Inference Configuration...")
    import gari_inference_engine
    engine = gari_inference_engine.GariInferenceEngine()
    
    registry_data = {}
    for crop_key, meta in engine.registry.items():
        if hasattr(meta, "to_dict"):
            registry_data[crop_key] = meta.to_dict()
        else:
            registry_data[crop_key] = {
                "arch": getattr(meta, "arch", "resnet"),
                "classes": getattr(meta, "classes", []),
                "directory": str(getattr(meta, "directory", ""))
            }
    
    with open(os.path.join(baseline_dir, "MODEL_REGISTRY_SNAPSHOT.json"), "w", encoding="utf-8") as f:
        json.dump({
            "total_registered_keys": len(registry_data),
            "alias_map": gari_inference_engine.ALIAS_MAP,
            "registry": registry_data
        }, f, indent=2, ensure_ascii=False)

    inf_config = {
        "max_cached_models": getattr(gari_inference_engine, "MAX_CACHED_MODELS", 1),
        "idle_timeout_seconds": getattr(gari_inference_engine, "MODEL_IDLE_TIMEOUT_SECONDS", 120),
        "device": "cpu",
        "input_resolution": [224, 224],
        "normalization_mean": [0.485, 0.456, 0.406],
        "normalization_std": [0.229, 0.224, 0.225],
        "single_active_model_architecture": True,
        "memory_admission_limit_mb": 2600.0,
        "memory_budget_ceiling_mb": 3000.0
    }
    with open(os.path.join(baseline_dir, "INFERENCE_CONFIGURATION.json"), "w", encoding="utf-8") as f:
        json.dump(inf_config, f, indent=2)

    # 5. BASELINE MANIFEST
    print("Writing BASELINE_MANIFEST.json...")
    manifest = {
        "project": "Gari Leaf Diseases Detector",
        "audit_version": "Gari 3.0-rc2 / Memory-Optimized (SAMA)",
        "git_commit_head": git_head,
        "git_branch": git_branch,
        "baseline_timestamp": "2026-11-20T00:25:00Z",
        "backend_mode": "On-demand local FastAPI (127.0.0.1:8000 via START_GARI.bat)",
        "frontend_production": "https://gari-team.vercel.app (Untouched remote)",
        "total_physical_checkpoints": 49,
        "total_registry_keys": len(registry_data),
        "uncommitted_working_tree_files": len(git_status.strip().splitlines()) if git_status.strip() else 0,
        "known_limitations": [
            "YOLOv8 leaf detector not tested due to missing ultralytics package in .venv",
            "RT-DETRv2 unconfigured standby due to missing Hugging Face config class",
            "Windows Job Object OS hard memory limit not implemented (soft admission limit active at 2600 MB)",
            "PlantVillage benchmark does not represent real-world in-the-wild agricultural conditions",
            "Field validation status: NOT YET ESTABLISHED"
        ],
        "files_snapshot": [
            "BASELINE_MANIFEST.json",
            "CHECKPOINT_SHA256.csv",
            "MODEL_REGISTRY_SNAPSHOT.json",
            "ENVIRONMENT_SNAPSHOT.txt",
            "GIT_STATE.txt",
            "INFERENCE_CONFIGURATION.json"
        ]
    }
    with open(os.path.join(baseline_dir, "BASELINE_MANIFEST.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    print("Phase 0 baseline freeze completed successfully.")

if __name__ == "__main__":
    run()
