"""
GARI Field Benchmark — Core Benchmark Inference Execution Engine.
Interfaces safely with GariInferenceEngine without modifying checkpoints or weights.
"""

import time
import os
import hashlib
from typing import Dict, Any, List, Optional
from PIL import Image

try:
    import gari_inference_engine
except ImportError:
    import sys
    sys.path.insert(0, os.path.abspath("."))
    import gari_inference_engine


class BenchmarkEngine:
    """Executes model inference for benchmark records and captures raw scientific telemetry."""

    def __init__(self, confidence_threshold: float = 0.5):
        self.inference_engine = gari_inference_engine.GariInferenceEngine()
        self.supported_crops = set(self.inference_engine.registry.keys())
        self.confidence_threshold = confidence_threshold

    def get_supported_crops(self) -> List[str]:
        return sorted(list(self.supported_crops))

    def run_single(self, crop_species: str, image_path: str) -> Dict[str, Any]:
        """
        Runs single image inference.
        Returns detailed raw prediction record.
        """
        t0 = time.perf_counter()
        
        # Calculate image SHA256
        sha256 = ""
        with open(image_path, "rb") as f:
            sha256 = hashlib.sha256(f.read()).hexdigest()

        # Run inference via official Gari engine
        with Image.open(image_path) as img:
            diag_result = self.inference_engine.predict(
                img,
                crop_id=crop_species,
                mode="manual"
            )
        latency_sec = time.perf_counter() - t0

        top1_label = diag_result.get("class_id") or diag_result.get("prediction", "Unknown")
        confidence = float(diag_result.get("confidence", 0.0))
        top3_classes = [p.get("class_id") or p.get("label", "") for p in diag_result.get("top_predictions", [])[:3]]
        
        # Capture model metadata
        resolved_crop = diag_result.get("crop_id") or diag_result.get("crop", crop_species)
        model_entry = self.inference_engine.registry.get(resolved_crop) or self.inference_engine.registry.get(resolved_crop.capitalize())
        checkpoint_path = getattr(model_entry, "weight_path", "") if model_entry else ""
        checkpoint_sha = ""
        if checkpoint_path and os.path.exists(checkpoint_path):
            with open(checkpoint_path, "rb") as f:
                checkpoint_sha = hashlib.sha256(f.read()).hexdigest()

        return {
            "crop_species": crop_species,
            "resolved_crop": resolved_crop,
            "image_path": image_path,
            "image_sha256": sha256,
            "model_architecture": diag_result.get("model_arch") or getattr(model_entry, "arch", "resnet"),
            "checkpoint_sha256": checkpoint_sha,
            "top1_prediction": top1_label,
            "prediction_label_vi": diag_result.get("prediction"),
            "confidence": confidence,
            "top3_predictions": top3_classes,
            "raw_predictions": diag_result.get("top_predictions", []),
            "latency_seconds": latency_sec,
            "inference_success": diag_result.get("success", False),
            "error_message": None if diag_result.get("success", False) else diag_result.get("message")
        }
