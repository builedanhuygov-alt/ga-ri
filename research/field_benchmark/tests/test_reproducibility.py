"""
Unit Test: Reproducibility of Benchmark Execution Across Consecutive Runs.
"""

import unittest
import tempfile
import os
import json
from research.field_benchmark.benchmark_engine.runner import BenchmarkRunner
from research.field_benchmark.tests.fixtures.synthetic_fixtures import get_mock_synthetic_manifest_records


class TestReproducibility(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.output_dir = os.path.join(self.temp_dir, "reports")
        self.records = get_mock_synthetic_manifest_records(self.temp_dir)
        self.manifest_path = os.path.join(self.temp_dir, "repro_manifest.json")
        with open(self.manifest_path, "w", encoding="utf-8") as f:
            json.dump({"records": self.records}, f)

        self.runner = BenchmarkRunner(output_dir=self.output_dir)

    def test_consecutive_runs_yield_identical_metrics(self):
        run1 = self.runner.run(manifest_path=self.manifest_path, run_name="run1")
        run2 = self.runner.run(manifest_path=self.manifest_path, run_name="run2")

        clf1 = run1["classification_metrics"]
        clf2 = run2["classification_metrics"]

        self.assertEqual(clf1["accuracy"], clf2["accuracy"])
        self.assertEqual(clf1["macro_f1"], clf2["macro_f1"])
        self.assertEqual(clf1["confusion_matrix"], clf2["confusion_matrix"])

        cal1 = run1["calibration_metrics"]
        cal2 = run2["calibration_metrics"]

        self.assertAlmostEqual(cal1["ece"], cal2["ece"], places=7)
        self.assertAlmostEqual(cal1["brier_score"], cal2["brier_score"], places=7)


if __name__ == "__main__":
    unittest.main()
