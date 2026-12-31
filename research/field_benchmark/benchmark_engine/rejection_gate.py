"""
GARI Field Benchmark — Rejection, Out-of-Domain, and Abstention Gate.
Detects unsupported crops, invalid images, unknown conditions, and low-confidence predictions.
"""

import os
from typing import Dict, Any, Optional, Tuple, Set


class BenchmarkRejectionGate:
    """Manages rejection policies for the scientific evaluation pipeline."""

    def __init__(self, supported_crops: Set[str], confidence_threshold: float = 0.5):
        self.supported_crops = {c.lower() for c in supported_crops}
        self.confidence_threshold = confidence_threshold

    def evaluate_pre_inference(self, crop_species: str, image_path: Optional[str]) -> Tuple[bool, Optional[str]]:
        """
        Determines whether an inference request should be rejected before execution.
        Returns (is_rejected, rejection_reason).
        """
        if not crop_species or crop_species.lower() not in self.supported_crops:
            return True, f"UNSUPPORTED_CROP: '{crop_species}' is not in the active model registry"

        if not image_path or not os.path.exists(image_path):
            return True, f"IMAGE_NOT_FOUND: Path '{image_path}' does not exist on disk"

        file_size = os.path.getsize(image_path)
        if file_size == 0:
            return True, "INVALID_IMAGE: File is 0 bytes"
        if file_size > 20 * 1024 * 1024:
            return True, "PAYLOAD_TOO_LARGE: Image exceeds 20MB limit"

        return False, None

    def evaluate_post_inference(self, confidence: float) -> Tuple[bool, Optional[str]]:
        """
        Determines whether a prediction should be abstained from based on confidence.
        Returns (is_abstained, abstention_reason).
        """
        if confidence < self.confidence_threshold:
            return True, f"LOW_CONFIDENCE_ABSTENTION: Confidence {confidence:.4f} < {self.confidence_threshold:.4f}"
        return False, None
