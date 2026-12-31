"""
Unit Test: Model Prediction Telemetry and Format Logging.
"""

import unittest
import tempfile
import os
import json
import csv
from research.field_benchmark.benchmark_engine.runner import BenchmarkRunner
from research.field_benchmark.tests.fixtures.synthetic_fixtures import get_mock_synthetic_manifest_records, FIXTURE_TAG


class TestPredictionLogging(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.output_dir = os.path.join(self.temp_dir, "reports")
        self.records = get_mock_synthetic_manifest_records(self.temp_dir)
        
        # Write temporary manifest
        self.manifest_path = os.path.join(self.temp_dir, "test_manifest.json")
        with open(self.manifest_path, "w", encoding="utf-8") as f:
            json.dump({"records": self.records}, f)

        self.runner = BenchmarkRunner(output_dir=self.output_dir)

    def test_runner_produces_csv_and_jsonl_with_required_fields(self):
        summary = self.runner.run(manifest_path=self.manifest_path, run_name="unit_test_run")
        
        self.assertIn("artifacts", summary)
        csv_file = summary["artifacts"]["csv_predictions"]
        jsonl_file = summary["artifacts"]["jsonl_predictions"]

        self.assertTrue(os.path.exists(csv_file))
        self.assertTrue(os.path.exists(jsonl_file))

        # Check CSV headers
        with open(csv_file, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            row = next(reader)
            self.assertIn("image_id", row)
            self.assertIn("crop_species", row)
            self.assertIn("ground_truth_label", row)
            self.assertIn("confidence", row)
            self.assertIn("is_correct", row)
            self.assertIn("latency_sec", row)

        # Check JSONL line count
        with open(jsonl_file, "r", encoding="utf-8") as f:
            lines = [l for l in f if l.strip()]
            self.assertEqual(len(lines), len(self.records))


if __name__ == "__main__":
    unittest.main()
