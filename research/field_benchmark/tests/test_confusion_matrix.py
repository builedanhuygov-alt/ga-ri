"""
Unit Test: Confusion Matrix Generation and Label Ordering Integrity.
"""

import unittest
from research.field_benchmark.metrics.classification import compute_confusion_matrix


class TestConfusionMatrix(unittest.TestCase):

    def test_confusion_matrix_dimensions_and_counts(self):
        y_true = ["Healthy", "Rust", "Blight", "Healthy"]
        y_pred = ["Healthy", "Rust", "Healthy", "Rust"]
        labels = ["Blight", "Healthy", "Rust"]

        cm, label_to_idx = compute_confusion_matrix(y_true, y_pred, labels)

        self.assertEqual(len(cm), 3)
        self.assertEqual(len(cm[0]), 3)

        # True Blight (1 sample) predicted as Healthy (row 0, col 1)
        self.assertEqual(cm[label_to_idx["Blight"]][label_to_idx["Healthy"]], 1)
        # True Healthy (2 samples): 1 as Healthy (row 1, col 1), 1 as Rust (row 1, col 2)
        self.assertEqual(cm[label_to_idx["Healthy"]][label_to_idx["Healthy"]], 1)
        self.assertEqual(cm[label_to_idx["Healthy"]][label_to_idx["Rust"]], 1)
        # True Rust (1 sample): 1 as Rust (row 2, col 2)
        self.assertEqual(cm[label_to_idx["Rust"]][label_to_idx["Rust"]], 1)


if __name__ == "__main__":
    unittest.main()
