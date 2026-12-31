"""
Unit Test: Blind Test Partition Isolation and Leakage Guard.
"""

import unittest
from research.field_benchmark.benchmark_engine.data_loader import FieldDataLoader
from research.field_benchmark.schemas.field_schema import DatasetSplit, LabelQualityLevel
import tempfile
import json
import os
from research.field_benchmark.tests.fixtures.synthetic_fixtures import get_mock_synthetic_manifest_records


class TestBlindTestIsolation(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.records = get_mock_synthetic_manifest_records(self.temp_dir)
        self.manifest_path = os.path.join(self.temp_dir, "split_manifest.json")
        with open(self.manifest_path, "w", encoding="utf-8") as f:
            json.dump({"records": self.records}, f)

        self.loader = FieldDataLoader(self.manifest_path)
        self.loader.load()

    def test_filter_isolates_blind_test_set(self):
        blind_records = self.loader.filter(split=DatasetSplit.BLIND_TEST)
        dev_records = self.loader.filter(split=DatasetSplit.DEVELOPMENT)

        self.assertGreater(len(blind_records), 0)
        self.assertGreater(len(dev_records), 0)

        blind_ids = {r.image_id for r in blind_records}
        dev_ids = {r.image_id for r in dev_records}

        # Zero intersection
        self.assertEqual(len(blind_ids & dev_ids), 0)

        # Ensure all blind records are explicitly flagged
        for r in blind_records:
            self.assertEqual(r.split, DatasetSplit.BLIND_TEST)


if __name__ == "__main__":
    unittest.main()
