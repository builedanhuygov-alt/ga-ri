"""
Unit Test: Unsupported Crop Rejection (e.g. Durian, Dragonfruit, Fictional Crops).
"""

import unittest
from research.field_benchmark.benchmark_engine.rejection_gate import BenchmarkRejectionGate


class TestUnsupportedCrop(unittest.TestCase):

    def setUp(self):
        # Supported crops match active Gari registry
        self.supported = {"Corn", "Tomato", "Coffee", "Pepper", "Rice", "Apple", "Potato"}
        self.gate = BenchmarkRejectionGate(supported_crops=self.supported)

    def test_unsupported_crop_rejected_early(self):
        is_rejected, reason = self.gate.evaluate_pre_inference(
            crop_species="Durian",
            image_path="dummy_path.jpg"
        )
        self.assertTrue(is_rejected)
        self.assertIn("UNSUPPORTED_CROP", reason)
        self.assertIn("Durian", reason)

    def test_supported_crop_case_insensitive(self):
        # Image does not exist so rejection will be IMAGE_NOT_FOUND, NOT UNSUPPORTED_CROP
        is_rejected, reason = self.gate.evaluate_pre_inference(
            crop_species="cOrN",
            image_path="dummy_path.jpg"
        )
        self.assertTrue(is_rejected)
        self.assertNotIn("UNSUPPORTED_CROP", reason)
        self.assertIn("IMAGE_NOT_FOUND", reason)


if __name__ == "__main__":
    unittest.main()
