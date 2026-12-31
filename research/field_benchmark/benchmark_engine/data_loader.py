"""
GARI Field Benchmark — Data Loader & Manifest Parser.
Parses, validates, and filters dataset manifests for benchmark execution.
"""

import os
import csv
import json
from typing import List, Dict, Any, Optional, Tuple
from ..schemas.field_schema import FieldImageMetadata, LabelQualityLevel, DatasetSplit


class FieldDataLoader:
    """Loads and validates agricultural field benchmark manifests."""

    def __init__(self, manifest_path: str):
        self.manifest_path = manifest_path
        self.records: List[FieldImageMetadata] = []
        self.validation_errors: List[Tuple[str, List[str]]] = []

    def load(self) -> List[FieldImageMetadata]:
        if not os.path.exists(self.manifest_path):
            raise FileNotFoundError(f"Manifest not found: {self.manifest_path}")

        raw_records: List[Dict[str, Any]] = []
        if self.manifest_path.endswith(".csv"):
            with open(self.manifest_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if any(row.values()):  # Skip completely empty rows
                        raw_records.append(row)
        elif self.manifest_path.endswith(".json"):
            with open(self.manifest_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    raw_records = data
                elif isinstance(data, dict) and "records" in data:
                    raw_records = data["records"]
                else:
                    raise ValueError("JSON manifest must be an array or contain a 'records' key")
        else:
            raise ValueError("Manifest file must be .csv or .json")

        self.records = []
        self.validation_errors = []

        for idx, r in enumerate(raw_records):
            img_id = r.get("image_id", f"row_{idx}")
            try:
                item = FieldImageMetadata.from_dict(r)
                errs = item.validate()
                if errs:
                    self.validation_errors.append((img_id, errs))
                else:
                    self.records.append(item)
            except Exception as e:
                self.validation_errors.append((img_id, [str(e)]))

        return self.records

    def filter(
        self,
        split: Optional[DatasetSplit] = None,
        min_quality: Optional[LabelQualityLevel] = None,
        crop_species: Optional[str] = None
    ) -> List[FieldImageMetadata]:
        """Filters validated records by split, label quality, or crop."""
        filtered = self.records

        if split is not None:
            filtered = [r for r in filtered if r.split == split]

        if min_quality is not None:
            if min_quality == LabelQualityLevel.LEVEL_A:
                filtered = [r for r in filtered if r.label_quality == LabelQualityLevel.LEVEL_A]
            elif min_quality == LabelQualityLevel.LEVEL_B:
                filtered = [r for r in filtered if r.label_quality in (LabelQualityLevel.LEVEL_A, LabelQualityLevel.LEVEL_B)]

        if crop_species is not None:
            filtered = [r for r in filtered if r.crop_species.lower() == crop_species.lower()]

        return filtered
