"""
Unit Test: Accuracy, F1, ECE, Brier Score, and Selective Risk Metric Calculations.
"""

import unittest
from research.field_benchmark.metrics.classification import compute_classification_metrics
from research.field_benchmark.metrics.calibration import compute_calibration_metrics, compute_ece, compute_brier_score
from research.field_benchmark.metrics.selective_risk import compute_selective_risk_curve


class TestMetricCalculation(unittest.TestCase):

    def test_perfect_classification_metrics(self):
        y_true = ["A", "B", "C", "A", "B"]
        y_pred = ["A", "B", "C", "A", "B"]
        res = compute_classification_metrics(y_true, y_pred)
        self.assertEqual(res["accuracy"], 1.0)
        self.assertEqual(res["balanced_accuracy"], 1.0)
        self.assertEqual(res["macro_f1"], 1.0)

    def test_known_classification_metrics(self):
        # 3 classes: A, B, C
        y_true = ["A", "A", "B", "C"]
        y_pred = ["A", "B", "B", "C"]
        # A: TP=1, FP=0, FN=1 -> Prec=1.0, Rec=0.5, F1=0.6667
        # B: TP=1, FP=1, FN=0 -> Prec=0.5, Rec=1.0, F1=0.6667
        # C: TP=1, FP=0, FN=0 -> Prec=1.0, Rec=1.0, F1=1.0
        res = compute_classification_metrics(y_true, y_pred)
        self.assertEqual(res["accuracy"], 0.75)
        self.assertAlmostEqual(res["balanced_accuracy"], (0.5 + 1.0 + 1.0) / 3, places=4)
        self.assertAlmostEqual(res["macro_f1"], (2/3 + 2/3 + 1.0) / 3, places=4)

    def test_calibration_ece_and_brier(self):
        # 2 predictions: conf 0.9 (correct), conf 0.8 (incorrect)
        confidences = [0.9, 0.8]
        correct = [True, False]
        brier = compute_brier_score(confidences, correct)
        # Expected brier: ((0.9 - 1.0)^2 + (0.8 - 0.0)^2) / 2 = (0.01 + 0.64) / 2 = 0.325
        self.assertAlmostEqual(brier, 0.325, places=4)

        cal = compute_calibration_metrics(confidences, correct, high_conf_threshold=0.85)
        self.assertEqual(cal["high_confidence_samples"], 1)
        self.assertEqual(cal["high_confidence_errors"], 0)
        self.assertEqual(cal["high_confidence_error_rate"], 0.0)

    def test_selective_risk_curve(self):
        confidences = [0.95, 0.85, 0.65, 0.40]
        correct = [True, True, False, False]
        # At threshold 0.8: accepted = [0.95, 0.85] (both correct) -> coverage = 0.5, risk = 0.0
        # At threshold 0.5: accepted = [0.95, 0.85, 0.65] (2 correct, 1 error) -> coverage = 0.75, risk = 1/3
        curve = compute_selective_risk_curve(confidences, correct, thresholds=[0.5, 0.8])
        t_50 = next(c for c in curve if c["threshold"] == 0.5)
        t_80 = next(c for c in curve if c["threshold"] == 0.8)

        self.assertEqual(t_80["coverage"], 0.5)
        self.assertEqual(t_80["selective_risk"], 0.0)
        self.assertEqual(t_50["coverage"], 0.75)
        self.assertAlmostEqual(t_50["selective_risk"], 1/3, places=4)


if __name__ == "__main__":
    unittest.main()
