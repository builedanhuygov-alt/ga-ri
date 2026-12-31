"""
GARI Field Benchmark — Slice & Robustness Evaluation Engine.
Evaluates accuracy across lighting, background, camera, image quality, and leaf occlusion conditions.
"""

from typing import List, Dict, Any, Tuple
from collections import defaultdict


def compute_slice_breakdown(
    metadata_records: List[Dict[str, Any]],
    correct: List[bool],
    slice_key: str
) -> Dict[str, Dict[str, Any]]:
    """
    Computes accuracy, sample count, and error breakdown across a metadata attribute slice.
    """
    counts: Dict[str, int] = defaultdict(int)
    correct_counts: Dict[str, int] = defaultdict(int)

    for record, is_corr in zip(metadata_records, correct):
        val = str(record.get(slice_key, "Unknown"))
        counts[val] += 1
        if is_corr:
            correct_counts[val] += 1

    result: Dict[str, Dict[str, Any]] = {}
    for val, total in sorted(counts.items(), key=lambda x: x[0]):
        c = correct_counts[val]
        acc = float(c / total) if total > 0 else 0.0
        result[val] = {
            "total_samples": total,
            "correct_samples": c,
            "error_samples": total - c,
            "accuracy": acc
        }
    return result


def compute_comprehensive_robustness(
    metadata_records: List[Dict[str, Any]],
    correct: List[bool]
) -> Dict[str, Dict[str, Dict[str, Any]]]:
    """
    Evaluates all standard slices required by the Field Benchmark Protocol:
    lighting_condition, background_condition, image_quality, camera_device, leaf_visibility, crop_species.
    """
    slice_keys = [
        "lighting_condition",
        "background_condition",
        "image_quality",
        "camera_device",
        "leaf_visibility",
        "crop_species"
    ]
    return {
        key: compute_slice_breakdown(metadata_records, correct, key)
        for key in slice_keys
    }
