"""
GARI Field Benchmark — Selective Prediction, Abstention, and Risk Evaluation.
Evaluates model behavior when rejecting uncertain predictions based on confidence thresholds.
"""

from typing import List, Dict, Any, Tuple
import numpy as np


def compute_selective_risk_curve(
    confidences: List[float],
    correct: List[bool],
    thresholds: List[float] = None
) -> List[Dict[str, Any]]:
    """
    Computes Coverage, Rejection Rate, and Selective Risk for varying confidence thresholds:
    - Coverage = |{i : conf_i >= threshold}| / N
    - Rejection Rate = 1 - Coverage
    - Selective Risk = |{i : conf_i >= threshold and not correct_i}| / |{i : conf_i >= threshold}|
    - Selective Accuracy = 1 - Selective Risk
    """
    if thresholds is None:
        thresholds = [0.0, 0.5, 0.6, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95]

    n = len(confidences)
    if n == 0:
        return []

    conf_arr = np.array(confidences, dtype=np.float64)
    corr_arr = np.array(correct, dtype=np.bool_)

    curve: List[Dict[str, Any]] = []

    for t in sorted(thresholds):
        accepted_mask = conf_arr >= t
        accepted_count = int(np.sum(accepted_mask))
        rejected_count = n - accepted_count

        coverage = float(accepted_count / n)
        rejection_rate = float(rejected_count / n)

        if accepted_count > 0:
            accepted_errors = int(np.sum(accepted_mask & (~corr_arr)))
            selective_risk = float(accepted_errors / accepted_count)
            selective_acc = 1.0 - selective_risk
        else:
            accepted_errors = 0
            selective_risk = 0.0
            selective_acc = 1.0

        curve.append({
            "threshold": float(t),
            "coverage": coverage,
            "rejection_rate": rejection_rate,
            "accepted_samples": accepted_count,
            "rejected_samples": rejected_count,
            "accepted_errors": accepted_errors,
            "selective_risk": selective_risk,
            "selective_accuracy": selective_acc
        })

    return curve
