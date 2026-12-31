"""
Unit Test: Duplicate Image, Hash, Specimen, Missing Metadata, and Perceptual Duplicate Screening.
"""

import unittest
import tempfile
import os
from PIL import Image
from research.field_benchmark.analysis.leakage_detector import DataLeakageDetector, compute_dhash, hamming_distance


class TestDuplicateDetection(unittest.TestCase):

    def test_duplicate_image_ids_detected(self):
        records = [
            {"image_id": "IMG_001", "sha256_hash": "a" * 64, "split": "Development"},
            {"image_id": "IMG_001", "sha256_hash": "b" * 64, "split": "Validation"},
            {"image_id": "IMG_002", "sha256_hash": "c" * 64, "split": "Blind_Test"}
        ]
        detector = DataLeakageDetector(records)
        report = detector.audit()
        self.assertTrue(report["has_duplicate_images"])
        self.assertIn("IMG_001", report["duplicate_image_ids"])

    def test_duplicate_hashes_detected(self):
        records = [
            {"image_id": "IMG_001", "sha256_hash": "a" * 64, "split": "Development"},
            {"image_id": "IMG_002", "sha256_hash": "a" * 64, "split": "Blind_Test"}
        ]
        detector = DataLeakageDetector(records)
        report = detector.audit()
        self.assertTrue(report["has_duplicate_images"])
        self.assertIn("a" * 64, report["duplicate_hashes"])

    def test_empty_dataset_handling(self):
        detector = DataLeakageDetector([])
        report = detector.audit()
        self.assertEqual(report["total_records"], 0)
        self.assertEqual(report["leakage_status"], "EMPTY_DATASET")
        self.assertFalse(report["has_critical_leakage"])

    def test_missing_metadata_tracking(self):
        records = [
            {"image_id": "", "sha256_hash": "", "collection_session_id": "", "split": "Development"},
            {"image_id": "IMG_VALID", "sha256_hash": "b" * 64, "collection_session_id": "SES_01", "split": "Blind_Test"}
        ]
        detector = DataLeakageDetector(records)
        report = detector.audit()
        self.assertEqual(report["missing_metadata"]["missing_image_ids"], 1)
        self.assertEqual(report["missing_metadata"]["missing_hashes"], 1)
        self.assertEqual(report["missing_metadata"]["missing_sessions"], 1)

    def test_perceptual_duplicate_candidate_screening(self):
        temp_dir = tempfile.mkdtemp()
        img1_path = os.path.join(temp_dir, "img1.png")
        img2_path = os.path.join(temp_dir, "img2.png")  # Identical image
        img3_path = os.path.join(temp_dir, "img3.png")  # Completely different image

        # img1: left white, right black -> non-zero dHash
        img1 = Image.new("L", (16, 16), 0)
        for x in range(0, 8):
            for y in range(16):
                img1.putpixel((x, y), 255)
        img1.save(img1_path, "PNG")
        img1.save(img2_path, "PNG")

        # img3: uniform white -> dHash = 0 (Hamming distance = 16)
        img3 = Image.new("L", (16, 16), 255)
        img3.save(img3_path, "PNG")

        records = [
            {"image_id": "ID_1", "file_path": img1_path},
            {"image_id": "ID_2", "file_path": img2_path},
            {"image_id": "ID_3", "file_path": img3_path}
        ]
        detector = DataLeakageDetector(records)
        candidates = detector.audit_perceptual_duplicates(max_hamming_distance=4)

        # Only ID_1 and ID_2 should be flagged as perceptual candidates (distance = 0)
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0]["image_id_1"], "ID_1")
        self.assertEqual(candidates[0]["image_id_2"], "ID_2")
        self.assertEqual(candidates[0]["hamming_distance"], 0)
        self.assertEqual(candidates[0]["action_taken"], "NONE_ADVISORY_ONLY")
        self.assertTrue(candidates[0]["requires_human_pathologist_review"])


if __name__ == "__main__":
    unittest.main()
