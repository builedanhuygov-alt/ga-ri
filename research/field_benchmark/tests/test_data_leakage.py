"""
Unit Test: Data Leakage Prevention across Development and Blind Test Partitions.
"""

import unittest
from research.field_benchmark.analysis.leakage_detector import DataLeakageDetector


class TestDataLeakage(unittest.TestCase):

    def test_clean_split_no_leakage(self):
        records = [
            {"image_id": "IMG_01", "sha256_hash": "1" * 64, "specimen_id": "SP_01", "collection_session_id": "SES_01", "split": "Development"},
            {"image_id": "IMG_02", "sha256_hash": "2" * 64, "specimen_id": "SP_02", "collection_session_id": "SES_01", "split": "Development"},
            {"image_id": "IMG_03", "sha256_hash": "3" * 64, "specimen_id": "SP_03", "collection_session_id": "SES_02", "split": "Blind_Test"},
            {"image_id": "IMG_04", "sha256_hash": "4" * 64, "specimen_id": "SP_04", "collection_session_id": "SES_02", "split": "Blind_Test"}
        ]
        detector = DataLeakageDetector(records)
        report = detector.audit()
        self.assertFalse(report["has_critical_leakage"])
        self.assertEqual(report["leakage_status"], "CLEAN_ISOLATED")

    def test_specimen_leakage_detected(self):
        records = [
            {"image_id": "IMG_01", "sha256_hash": "1" * 64, "specimen_id": "SP_LEAK", "collection_session_id": "SES_01", "split": "Development"},
            {"image_id": "IMG_02", "sha256_hash": "2" * 64, "specimen_id": "SP_LEAK", "collection_session_id": "SES_02", "split": "Blind_Test"}
        ]
        detector = DataLeakageDetector(records)
        report = detector.audit()
        self.assertTrue(report["has_critical_leakage"])
        self.assertIn("Development_vs_Blind_Test", report["leaked_specimens_across_splits"])
        self.assertIn("SP_LEAK", report["leaked_specimens_across_splits"]["Development_vs_Blind_Test"])

    def test_session_leakage_detected(self):
        records = [
            {"image_id": "IMG_01", "sha256_hash": "1" * 64, "specimen_id": "SP_01", "collection_session_id": "SES_SHARED", "split": "Development"},
            {"image_id": "IMG_02", "sha256_hash": "2" * 64, "specimen_id": "SP_02", "collection_session_id": "SES_SHARED", "split": "Blind_Test"}
        ]
        detector = DataLeakageDetector(records)
        report = detector.audit()
        self.assertTrue(report["has_critical_leakage"])
        self.assertIn("Development_vs_Blind_Test", report["leaked_sessions_across_splits"])


if __name__ == "__main__":
    unittest.main()
