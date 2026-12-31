"""
GARI Field Benchmark — Classification Metrics Calculation Engine.
Calculates Accuracy, Balanced Accuracy, Macro/Weighted/Per-class F1, Precision, Recall, and Confusion Matrix.
"""

from typing import List, Dict, Any, Tuple, Optional
from collections import defaultdict
import numpy as np


def compute_confusion_matrix(y_true: List[str], y_pred: List[str], labels: List[str]) -> Tuple[List[List[int]], Dict[str, int]]:
    """Generates standard square confusion matrix according to ordered labels."""
    label_to_idx = {l: i for i, l in enumerate(labels)}
    n = len(labels)
    cm = [[0 for _ in range(n)] for _ in range(n)]
    
    for t, p in zip(y_true, y_pred):
        if t in label_to_idx and p in label_to_idx:
            cm[label_to_idx[t]][label_to_idx[p]] += 1
            
    return cm, label_to_idx


def compute_classification_metrics(
    y_true: List[str],
    y_pred: List[str],
    top3_preds: Optional[List[List[str]]] = None,
    classes: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    Computes rigorous classification metrics without rounding raw arrays.
    Returns: accuracy, balanced_accuracy, macro_f1, weighted_f1, per_class_metrics, confusion_matrix, top1, top3.
    """
    total = len(y_true)
    if total == 0:
        return {
            "total_samples": 0,
            "accuracy": 0.0,
            "balanced_accuracy": 0.0,
            "macro_f1": 0.0,
            "weighted_f1": 0.0,
            "top1_accuracy": 0.0,
            "top3_accuracy": 0.0,
            "per_class": {},
            "confusion_matrix": []
        }

    # Distinct labels
    if classes is None:
        all_labels = sorted(list(set(y_true) | set(y_pred)))
    else:
        all_labels = list(classes)

    cm, label_to_idx = compute_confusion_matrix(y_true, y_pred, all_labels)
    
    # Per-class counts
    tp: Dict[str, int] = defaultdict(int)
    fp: Dict[str, int] = defaultdict(int)
    fn: Dict[str, int] = defaultdict(int)
    support: Dict[str, int] = defaultdict(int)

    for l in all_labels:
        idx = label_to_idx[l]
        tp[l] = cm[idx][idx]
        fp[l] = sum(cm[r][idx] for r in range(len(all_labels))) - tp[l]
        fn[l] = sum(cm[idx][c] for c in range(len(all_labels))) - tp[l]
        support[l] = sum(cm[idx][c] for c in range(len(all_labels)))

    per_class: Dict[str, Dict[str, float]] = {}
    f1_list: List[float] = []
    recall_list: List[float] = []

    for l in all_labels:
        s = support[l]
        precision = (tp[l] / (tp[l] + fp[l])) if (tp[l] + fp[l]) > 0 else 0.0
        recall = (tp[l] / (tp[l] + fn[l])) if (tp[l] + fn[l]) > 0 else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
        
        per_class[l] = {
            "precision": float(precision),
            "recall": float(recall),
            "f1_score": float(f1),
            "support": int(s),
            "tp": int(tp[l]),
            "fp": int(fp[l]),
            "fn": int(fn[l])
        }
        if s > 0:
            f1_list.append(f1)
            recall_list.append(recall)

    # Macro & Weighted metrics
    total_support = sum(support.values())
    macro_f1 = float(np.mean(f1_list)) if f1_list else 0.0
    balanced_acc = float(np.mean(recall_list)) if recall_list else 0.0
    
    weighted_f1 = 0.0
    if total_support > 0:
        weighted_f1 = float(sum(per_class[l]["f1_score"] * support[l] for l in all_labels) / total_support)

    correct_top1 = sum(1 for t, p in zip(y_true, y_pred) if t == p)
    top1_acc = float(correct_top1 / total)

    top3_acc = top1_acc
    if top3_preds is not None and len(top3_preds) == total:
        correct_top3 = sum(1 for t, top3 in zip(y_true, top3_preds) if t in top3)
        top3_acc = float(correct_top3 / total)

    return {
        "total_samples": total,
        "correct_samples": correct_top1,
        "accuracy": top1_acc,
        "balanced_accuracy": balanced_acc,
        "macro_f1": macro_f1,
        "weighted_f1": weighted_f1,
        "top1_accuracy": top1_acc,
        "top3_accuracy": top3_acc,
        "classes": all_labels,
        "per_class": per_class,
        "confusion_matrix": cm
    }
