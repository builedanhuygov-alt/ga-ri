"""
GARI Field Benchmark — End-to-End Benchmark Runner Orchestrator.
Loads manifest, executes inference, compares against ground truth, calculates metrics, and exports artifacts.
"""

import os
import json
import csv
import time
import datetime
from typing import List, Dict, Any, Optional

from .data_loader import FieldDataLoader
from .rejection_gate import BenchmarkRejectionGate
from .engine import BenchmarkEngine
from ..metrics.classification import compute_classification_metrics
from ..metrics.calibration import compute_calibration_metrics
from ..metrics.robustness import compute_comprehensive_robustness
from ..metrics.selective_risk import compute_selective_risk_curve
from ..schemas.field_schema import FieldImageMetadata, LabelQualityLevel, DatasetSplit


class BenchmarkRunner:
    """Orchestrates scientific field benchmark execution and reporting."""

    def __init__(self, output_dir: str = "research/field_benchmark/reports", confidence_threshold: float = 0.5):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
        self.engine = BenchmarkEngine(confidence_threshold=confidence_threshold)
        self.rejection_gate = BenchmarkRejectionGate(
            supported_crops=set(self.engine.get_supported_crops()),
            confidence_threshold=confidence_threshold
        )

    def run(
        self,
        manifest_path: str,
        split: Optional[DatasetSplit] = None,
        target_quality: LabelQualityLevel = LabelQualityLevel.LEVEL_A,
        run_name: str = "benchmark_run"
    ) -> Dict[str, Any]:
        """
        Executes benchmark run over target manifest and split.
        Returns full structured evaluation result.
        """
        loader = FieldDataLoader(manifest_path)
        all_records = loader.load()
        
        # Check if manifest is empty or has zero verified records
        if not all_records:
            return {
                "status": "NO_FIELD_DATA_COLLECTED",
                "message": "NO FIELD DATA — BENCHMARK NOT YET VALIDATED",
                "manifest_path": manifest_path,
                "total_records": 0,
                "verified_level_a_samples": 0
            }

        # Filter records
        eval_records = loader.filter(split=split, min_quality=target_quality)
        
        if not eval_records:
            return {
                "status": "NO_MATCHING_RECORDS",
                "message": f"No records found for split={split} and quality={target_quality}",
                "total_manifest_records": len(all_records),
                "evaluated_records": 0
            }

        raw_results: List[Dict[str, Any]] = []
        y_true: List[str] = []
        y_pred: List[str] = []
        top3_list: List[List[str]] = []
        confidences: List[float] = []
        correct_flags: List[bool] = []
        meta_dicts: List[Dict[str, Any]] = []

        for item in eval_records:
            meta_dict = item.to_dict()
            meta_dicts.append(meta_dict)
            
            # Step 1: Pre-inference rejection check
            is_rejected, reject_reason = self.rejection_gate.evaluate_pre_inference(
                crop_species=item.crop_species,
                image_path=item.file_path
            )

            if is_rejected:
                raw_results.append({
                    "image_id": item.image_id,
                    "crop_species": item.crop_species,
                    "resolved_crop": "",
                    "ground_truth_label": item.disease_label,
                    "ground_truth_status": item.disease_status.value,
                    "label_quality": item.label_quality.value,
                    "is_rejected": True,
                    "rejection_reason": reject_reason,
                    "prediction": None,
                    "confidence": 0.0,
                    "is_correct": False,
                    "top3_predictions": [],
                    "latency_sec": 0.0,
                    "checkpoint_sha256": ""
                })
                continue

            # Step 2: Inference execution
            try:
                inf_res = self.engine.run_single(
                    crop_species=item.crop_species,
                    image_path=item.file_path
                )
                pred_label = inf_res["top1_prediction"]
                conf = inf_res["confidence"]
                top3 = inf_res["top3_predictions"]
                latency = inf_res["latency_seconds"]

                # Ground-truth match
                is_correct = (pred_label.lower().strip() == item.disease_label.lower().strip())

                # Post-inference abstention check
                is_abstained, abstain_reason = self.rejection_gate.evaluate_post_inference(conf)

                record_output = {
                    "image_id": item.image_id,
                    "crop_species": item.crop_species,
                    "resolved_crop": inf_res["resolved_crop"],
                    "ground_truth_label": item.disease_label,
                    "ground_truth_status": item.disease_status.value,
                    "label_quality": item.label_quality.value,
                    "is_rejected": is_abstained,
                    "rejection_reason": abstain_reason,
                    "prediction": pred_label,
                    "confidence": conf,
                    "is_correct": is_correct,
                    "top3_predictions": top3,
                    "latency_sec": latency,
                    "checkpoint_sha256": inf_res["checkpoint_sha256"]
                }
                raw_results.append(record_output)

                # Collect for metrics
                y_true.append(item.disease_label)
                y_pred.append(pred_label)
                top3_list.append(top3)
                confidences.append(conf)
                correct_flags.append(is_correct)

            except Exception as e:
                raw_results.append({
                    "image_id": item.image_id,
                    "crop_species": item.crop_species,
                    "resolved_crop": "",
                    "ground_truth_label": item.disease_label,
                    "ground_truth_status": item.disease_status.value,
                    "label_quality": item.label_quality.value,
                    "is_rejected": True,
                    "rejection_reason": f"INFERENCE_EXCEPTION: {str(e)}",
                    "prediction": None,
                    "confidence": 0.0,
                    "is_correct": False,
                    "top3_predictions": [],
                    "latency_sec": 0.0,
                    "checkpoint_sha256": ""
                })

        # Calculate metrics
        clf_metrics = compute_classification_metrics(y_true, y_pred, top3_preds=top3_list)
        cal_metrics = compute_calibration_metrics(confidences, correct_flags)
        robust_metrics = compute_comprehensive_robustness(meta_dicts[:len(correct_flags)], correct_flags)
        risk_curve = compute_selective_risk_curve(confidences, correct_flags)

        timestamp_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S")
        
        # Export Raw CSV
        csv_path = os.path.join(self.output_dir, f"{run_name}_{timestamp_str}_predictions.csv")
        standard_fieldnames = [
            "image_id", "crop_species", "resolved_crop", "ground_truth_label",
            "ground_truth_status", "label_quality", "is_rejected", "rejection_reason",
            "prediction", "confidence", "is_correct", "top3_predictions",
            "latency_sec", "checkpoint_sha256"
        ]
        if raw_results:
            with open(csv_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=standard_fieldnames, extrasaction="ignore")
                writer.writeheader()
                for row in raw_results:
                    writer.writerow(row)

        # Export Raw JSONL
        jsonl_path = os.path.join(self.output_dir, f"{run_name}_{timestamp_str}_predictions.jsonl")
        with open(jsonl_path, "w", encoding="utf-8") as f:
            for row in raw_results:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

        # Summary Report
        summary_result = {
            "run_name": run_name,
            "timestamp_utc": timestamp_str,
            "manifest_path": manifest_path,
            "evaluated_split": split.value if split else "All",
            "target_quality": target_quality.value,
            "total_evaluated_samples": len(raw_results),
            "successful_inferences": len(y_pred),
            "classification_metrics": clf_metrics,
            "calibration_metrics": cal_metrics,
            "robustness_metrics": robust_metrics,
            "selective_risk_curve": risk_curve,
            "artifacts": {
                "csv_predictions": csv_path,
                "jsonl_predictions": jsonl_path
            }
        }

        summary_json_path = os.path.join(self.output_dir, f"{run_name}_{timestamp_str}_summary.json")
        with open(summary_json_path, "w", encoding="utf-8") as f:
            json.dump(summary_result, f, indent=2, ensure_ascii=False)

        summary_result["artifacts"]["summary_json"] = summary_json_path
        return summary_result
