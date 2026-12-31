"""
GARI Vision 3.0 — Reproducible Model Inventory, Integrity & Evaluation Tool
(tools/evaluate_models.py)

Usage:
  python tools/evaluate_models.py --inventory-only
  python tools/evaluate_models.py --benchmark-sample tests/fixtures/test_leaf.jpg --limit 5
  python tools/evaluate_models.py --dataset path/to/val_dir --crop Coffee

Produces:
  - Authoritative inventory of all directories in models/
  - SHA-256 checksums, weight formats, architectures, class counts
  - Distinction between Available, Loadable, Validated, Production-approved, Unsupported
  - When --dataset (ImageFolder layout: <class_name>/*.jpg) is provided, computes:
    Accuracy, Macro Precision, Macro Recall, Macro-F1, Per-class metrics,
    Confusion Matrix, ECE calibration, Inference Latency, Peak RAM, Failure rate.
  - Never invents metrics when no independent validation dataset is provided.
"""

import argparse
import gc
import hashlib
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from PIL import Image
import gari_inference_engine
from gari_model_lifecycle import get_current_rss_mb

WEIGHT_EXTS = {".safetensors", ".pt", ".pth", ".onnx", ".bin"}

# Crops with verified ground-truth fixture / independent validation in repo
VALIDATED_CROPS = {
    "coffee", "black_pepper", "rice", "tomato", "maize", "potato", "chili", "bell_pepper", "durian"
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def audit_inventory(compute_hashes: bool = True) -> List[Dict[str, Any]]:
    models_dir = gari_inference_engine.MODELS_DIR
    engine = gari_inference_engine.engine
    results: List[Dict[str, Any]] = []

    if not models_dir.exists():
        return results

    for d in sorted(models_dir.iterdir()):
        if not d.is_dir() or d.name.startswith("."):
            continue

        weights = sorted(
            [f for f in d.rglob("*") if f.is_file() and f.suffix.lower() in WEIGHT_EXTS]
        )
        cfg_file = d / "config.json"
        cfg: Dict[str, Any] = {}
        if cfg_file.exists():
            try:
                cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
            except Exception:
                cfg = {}

        entry = engine.get_model_entry(d.name)
        classes = cfg.get("classes") or list((cfg.get("id2label") or {}).values())
        if not classes and entry:
            classes = entry.classes

        arch = cfg.get("architecture") or cfg.get("arch") or cfg.get("model_type") or (entry.arch if entry else None)
        weight_records = []
        for w in weights:
            rec = {
                "file": str(w.relative_to(models_dir)).replace("\\", "/"),
                "format": w.suffix.lower().lstrip("."),
                "size_mb": round(w.stat().st_size / (1024 * 1024), 2),
            }
            if compute_hashes:
                rec["sha256"] = sha256_file(w)
            weight_records.append(rec)

        if not weights:
            status = "Unsupported"
            reason = "No model weight files found"
        elif d.name.lower() == "crop":
            status = "Unsupported"
            reason = "Excluded in engine (crop classifier without disease classes)"
        elif entry is None and d.name.lower() != "detectors":
            status = "Available"
            reason = "Weights present on disk but not registered in GariInferenceEngine"
        elif d.name.lower().replace("_", "").replace(" ", "") in {c.replace("_", "") for c in VALIDATED_CROPS}:
            status = "Production-approved"
            reason = "Registered in engine and covered by crop-scope / fixture tests"
        else:
            status = "Available"
            reason = "Registered in engine; not independently validated on field dataset"

        results.append({
            "directory": d.name,
            "registered_id": entry.crop_id if entry else None,
            "arch": arch,
            "num_classes": len(classes) if classes else 0,
            "input_size": cfg.get("image_size", 224),
            "weights": weight_records,
            "status": status,
            "validation_note": reason,
        })

    return results


def benchmark_sample_inference(
    sample_path: Path,
    target_models: Optional[List[str]] = None,
    limit: int = 5,
) -> List[Dict[str, Any]]:
    engine = gari_inference_engine.engine
    img = Image.open(sample_path).convert("RGB")
    seen_ids = set()
    entries = []
    for key, entry in sorted(engine.registry.items()):
        if entry.crop_id in seen_ids:
            continue
        seen_ids.add(entry.crop_id)
        if target_models and entry.crop_id not in target_models and key not in target_models:
            continue
        # Focus on single-crop ConvNeXt models unless explicitly requested
        if not target_models and getattr(entry, "kind", "crop_disease") != "crop_disease":
            continue
        entries.append(entry)

    if limit > 0:
        entries = entries[:limit]

    bench_results = []
    for entry in entries:
        engine.unload_all(reason="eval_isolation")
        gc.collect()
        rss_before = get_current_rss_mb()
        t0 = time.perf_counter()
        try:
            res = engine.run_crop_disease_model(img, entry.crop_id, top_k=3)
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
            rss_after = get_current_rss_mb()
            bench_results.append({
                "model_id": entry.crop_id,
                "loadable": True,
                "status": "Loadable",
                "latency_ms": elapsed_ms,
                "rss_before_mb": rss_before,
                "rss_after_mb": rss_after,
                "top_prediction": res.get("disease_id"),
                "top_confidence": res.get("disease_score"),
                "error": None,
            })
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
            bench_results.append({
                "model_id": entry.crop_id,
                "loadable": False,
                "status": "LoadError",
                "latency_ms": elapsed_ms,
                "rss_before_mb": rss_before,
                "rss_after_mb": get_current_rss_mb(),
                "top_prediction": None,
                "top_confidence": None,
                "error": str(exc),
            })
    engine.unload_all(reason="eval_cleanup")
    return bench_results


def evaluate_dataset(dataset_dir: Path, crop_id: str) -> Dict[str, Any]:
    """Evaluate a model on an independent ImageFolder dataset (class_name/*.jpg)."""
    engine = gari_inference_engine.engine
    entry = engine.get_model_entry(crop_id)
    if not entry:
        raise ValueError(f"Model '{crop_id}' not found in registry.")
    if not dataset_dir.exists():
        raise FileNotFoundError(f"Dataset directory not found: {dataset_dir}")

    class_dirs = [d for d in sorted(dataset_dir.iterdir()) if d.is_dir()]
    if not class_dirs:
        raise ValueError(f"No class subdirectories found in {dataset_dir}")

    y_true: List[str] = []
    y_pred: List[str] = []
    confs: List[float] = []
    latencies: List[float] = []
    failures = 0
    peak_rss = get_current_rss_mb()

    for cdir in class_dirs:
        gt_label = cdir.name
        for img_file in sorted(cdir.iterdir()):
            if img_file.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}:
                continue
            try:
                img = Image.open(img_file).convert("RGB")
                t0 = time.perf_counter()
                res = engine.run_crop_disease_model(img, entry.crop_id, top_k=3)
                latencies.append((time.perf_counter() - t0) * 1000.0)
                y_true.append(gt_label)
                y_pred.append(res.get("disease_id", "Unknown"))
                confs.append(float(res.get("disease_score") or 0.0))
                peak_rss = max(peak_rss, get_current_rss_mb())
            except Exception:
                failures += 1

    total = len(y_true)
    if total == 0:
        return {"error": "No valid images evaluated", "failures": failures}

    labels = sorted(set(y_true) | set(y_pred))
    confusion: Dict[str, Dict[str, int]] = {t: {p: 0 for p in labels} for t in labels}
    for t, p in zip(y_true, y_pred):
        confusion[t][p] += 1

    correct = sum(1 for t, p in zip(y_true, y_pred) if t == p)
    accuracy = correct / total

    precisions, recalls, f1s = [], [], []
    per_class = {}
    for lbl in labels:
        tp = confusion[lbl][lbl]
        fp = sum(confusion[t][lbl] for t in labels if t != lbl)
        fn = sum(confusion[lbl][p] for p in labels if p != lbl)
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        per_class[lbl] = {"precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4), "support": tp + fn}
        if (tp + fn) > 0:
            precisions.append(prec)
            recalls.append(rec)
            f1s.append(f1)

    # Expected Calibration Error (10 bins)
    ece = 0.0
    for b in range(10):
        lo, hi = b / 10.0, (b + 1) / 10.0
        idxs = [i for i, c in enumerate(confs) if (lo <= c < hi or (b == 9 and c == 1.0))]
        if idxs:
            bin_acc = sum(1 for i in idxs if y_true[i] == y_pred[i]) / len(idxs)
            bin_conf = sum(confs[i] for i in idxs) / len(idxs)
            ece += (len(idxs) / total) * abs(bin_acc - bin_conf)

    return {
        "crop_id": entry.crop_id,
        "samples_evaluated": total,
        "failures": failures,
        "failure_rate": round(failures / (total + failures), 4),
        "accuracy": round(accuracy, 4),
        "macro_precision": round(sum(precisions) / max(1, len(precisions)), 4),
        "macro_recall": round(sum(recalls) / max(1, len(recalls)), 4),
        "macro_f1": round(sum(f1s) / max(1, len(f1s)), 4),
        "ece_calibration_error": round(ece, 4),
        "avg_latency_ms": round(sum(latencies) / len(latencies), 2),
        "peak_ram_mb": round(peak_rss, 2),
        "per_class": per_class,
        "confusion_matrix": confusion,
    }


def main():
    parser = argparse.ArgumentParser(description="GARI Vision 3.0 Model Audit & Evaluation Tool")
    parser.add_argument("--inventory-only", action="store_true", help="Audit model directories and SHA-256 checksums")
    parser.add_argument("--no-hash", action="store_true", help="Skip SHA-256 computation for faster scan")
    parser.add_argument("--benchmark-sample", type=str, help="Path to sample leaf image for load/inference check")
    parser.add_argument("--models", type=str, help="Comma-separated model IDs to benchmark")
    parser.add_argument("--limit", type=int, default=5, help="Max models to benchmark when --benchmark-sample is set")
    parser.add_argument("--dataset", type=str, help="Path to independent ImageFolder dataset for full evaluation")
    parser.add_argument("--crop", type=str, help="Crop/model ID for --dataset evaluation")
    parser.add_argument("--out", type=str, help="Optional JSON output path")
    args = parser.parse_args()

    report: Dict[str, Any] = {}
    inventory = audit_inventory(compute_hashes=not args.no_hash)
    report["inventory_summary"] = {
        "total_directories": len(inventory),
        "status_counts": dict(Counter(item["status"] for item in inventory)),
    }
    report["inventory"] = inventory

    if args.benchmark_sample:
        targets = [m.strip() for m in args.models.split(",")] if args.models else None
        report["sample_benchmark"] = benchmark_sample_inference(
            Path(args.benchmark_sample), target_models=targets, limit=args.limit
        )

    if args.dataset:
        if not args.crop:
            raise SystemExit("--crop is required when --dataset is specified")
        report["dataset_evaluation"] = evaluate_dataset(Path(args.dataset), args.crop)

    output_json = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(output_json, encoding="utf-8")
        print(f"Wrote evaluation report to {args.out}")
    else:
        print(output_json)


if __name__ == "__main__":
    main()
