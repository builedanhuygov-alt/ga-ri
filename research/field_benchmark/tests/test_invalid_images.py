"""
Unit Test: Handling Invalid, Non-Existent, and Corrupted Image Files.
"""

import unittest
import tempfile
import os
from research.field_benchmark.benchmark_engine.rejection_gate import BenchmarkRejectionGate


class TestInvalidImages(unittest.TestCase):

    def setUp(self):
        self.gate = BenchmarkRejectionGate(supported_crops={"Corn", "Tomato", "Coffee", "Pepper", "Rice"})

    def test_nonexistent_image_path(self):
        is_rejected, reason = self.gate.evaluate_pre_inference("Corn", "non_existent_image_file.jpg")
        self.assertTrue(is_rejected)
        self.assertIn("IMAGE_NOT_FOUND", reason)

    def test_zero_byte_empty_file(self):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as tmp:
            tmp_path = tmp.name
        try:
            is_rejected, reason = self.gate.evaluate_pre_inference("Corn", tmp_path)
            self.assertTrue(is_rejected)
            self.assertIn("INVALID_IMAGE", reason)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)


if __name__ == "__main__":
    unittest.main()
