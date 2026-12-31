"""
GARI Field Benchmark — Calibration and Uncertainty Metrics Engine.
Computes Expected Calibration Error (ECE), Brier Score, Confidence Distribution, and High-Confidence Error Rates.
"""

from typing import List, Dict, Any, Tuple
import numpy as np


def compute_ece(confidences: List[float], correct: List[bool], n_bins: int = 10) -> Tuple[float, List[Dict[str, Any]]]:
    """
    Computes Expected Calibration Error (ECE) across uniform confidence bins.
    ECE = sum_{m=1}^M (|B_m| / N) * |acc(B_m) - conf(B_m)|
    """
    if len(confidences) == 0:
        return 0.0, []

    conf_arr = np.array(confidences, dtype=np.float64)
    corr_arr = np.array(correct, dtype=np.bool_)
    n = len(conf_arr)

    bin_boundaries = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    bin_details: List[Dict[str, Any]] = []

    for i in range(n_bins):
        bin_lower = bin_boundaries[i]
        bin_upper = bin_boundaries[i + 1]
        
        if i == n_bins - 1:
            in_bin = (conf_arr >= bin_lower) & (conf_arr <= bin_upper)
        else:
            in_bin = (conf_arr >= bin_lower) & (conf_arr < bin_upper)
            
        bin_size = int(np.sum(in_bin))
        
        if bin_size > 0:
            bin_acc = float(np.mean(corr_arr[in_bin]))
            bin_conf = float(np.mean(conf_arr[in_bin]))
            bin_error = abs(bin_acc - bin_conf)
            ece += (bin_size / n) * bin_error
        else:
            bin_acc = 0.0
            bin_conf = 0.0
            bin_error = 0.0

        bin_details.append({
            "bin_idx": i,
            "bin_range": [float(bin_lower), float(bin_upper)],
            "bin_size": bin_size,
            "accuracy": bin_acc,
            "avg_confidence": bin_conf,
            "calibration_gap": float(bin_error)
        })

    return float(ece), bin_details


def compute_brier_score(confidences: List[float], correct: List[bool]) -> float:
    """
    Computes Brier Score for binary correctness:
    Brier = (1/N) * sum((confidence - is_correct)^2)
    """
    if len(confidences) == 0:
        return 0.0
    conf_arr = np.array(confidences, dtype=np.float64)
    corr_arr = np.array(correct, dtype=np.float64)
    return float(np.mean((conf_arr - corr_arr) ** 2))


def compute_calibration_metrics(
    confidences: List[float],
    correct: List[bool],
    high_conf_threshold: float = 0.85
) -> Dict[str, Any]:
    """
    Computes comprehensive confidence calibration metrics.
    """
    n = len(confidences)
    if n == 0:
        return {
            "total_samples": 0,
            "ece": 0.0,
            "brier_score": 0.0,
            "high_confidence_error_rate": 0.0,
            "high_confidence_samples": 0,
            "high_confidence_errors": 0,
            "confidence_percentiles": {},
            "reliability_diagram_bins": []
        }

    conf_arr = np.array(confidences, dtype=np.float64)
    corr_arr = np.array(correct, dtype=np.bool_)

    ece, bin_details = compute_ece(confidences, correct, n_bins=10)
    brier = compute_brier_score(confidences, correct)

    high_conf_mask = conf_arr >= high_conf_threshold
    high_conf_total = int(np.sum(high_conf_mask))
    high_conf_errors = int(np.sum(high_conf_mask & (~corr_arr)))
    high_conf_error_rate = float(high_conf_errors / high_conf_total) if high_conf_total > 0 else 0.0

    percentiles = {
        "p25": float(np.percentile(conf_arr, 25)),
        "p50_median": float(np.median(conf_arr)),
        "p75": float(np.percentile(conf_arr, 75)),
        "p90": float(np.percentile(conf_arr, 90)),
        "p99": float(np.percentile(conf_arr, 99)),
        "mean": float(np.mean(conf_arr)),
        "std": float(np.std(conf_arr))
    }

    return {
        "total_samples": n,
        "ece": ece,
        "brier_score": brier,
        "high_confidence_threshold": high_conf_threshold,
        "high_confidence_samples": high_conf_total,
        "high_confidence_errors": high_conf_errors,
        "high_confidence_error_rate": high_conf_error_rate,
        "confidence_percentiles": percentiles,
        "reliability_diagram_bins": bin_details
    }
