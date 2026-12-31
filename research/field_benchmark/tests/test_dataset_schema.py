"""
Unit Test: Dataset Schema Validation & Enum Integrity.
"""

import unittest
from research.field_benchmark.schemas.field_schema import (
    FieldImageMetadata,
    DiseaseStatus,
    LabelQualityLevel,
    VerificationStatus,
    LightingCondition,
    BackgroundCondition,
    ImageQuality,
    LeafVisibility,
    ConsentStatus,
    DatasetSplit
)


class TestDatasetSchema(unittest.TestCase):

    def setUp(self):
        self.valid_payload = {
            "image_id": "IMG_TEST_001",
            "crop_species": "Coffee",
            "disease_label": "Coffee_Leaf_Rust",
            "disease_label_vi": "Bệnh gỉ sắt cà phê",
            "disease_status": DiseaseStatus.CONFIRMED_DISEASE,
            "label_quality": LabelQualityLevel.LEVEL_A,
            "ground_truth_source": "Lab_PCR_Verification",
            "verification_status": VerificationStatus.VERIFIED,
            "collection_location_id": "VN_DLK_01",
            "collection_session_id": "SES_20261120_01",
            "capture_date": "2026-11-20",
            "lighting_condition": LightingCondition.DIRECT_SUNLIGHT,
            "background_condition": BackgroundCondition.IN_SITU_FOLIAGE,
            "camera_device": "Samsung_S22",
            "image_quality": ImageQuality.HIGH,
            "leaf_visibility": LeafVisibility.SINGLE_CLEAN_LEAF,
            "consent_status": ConsentStatus.CONSENTED_PUBLIC_RESEARCH,
            "split": DatasetSplit.BLIND_TEST
        }

    def test_valid_metadata_passes(self):
        meta = FieldImageMetadata(**self.valid_payload)
        errors = meta.validate()
        self.assertEqual(len(errors), 0, f"Expected 0 errors, got: {errors}")

    def test_invalid_image_id(self):
        self.valid_payload["image_id"] = "bad id with spaces!"
        meta = FieldImageMetadata(**self.valid_payload)
        errors = meta.validate()
        self.assertTrue(any("Invalid image_id" in e for e in errors))

    def test_invalid_date_format(self):
        self.valid_payload["capture_date"] = "20-11-2026"
        meta = FieldImageMetadata(**self.valid_payload)
        errors = meta.validate()
        self.assertTrue(any("capture_date" in e for e in errors))

    def test_level_a_requires_verified_status(self):
        self.valid_payload["label_quality"] = LabelQualityLevel.LEVEL_A
        self.valid_payload["verification_status"] = VerificationStatus.UNVERIFIED
        meta = FieldImageMetadata(**self.valid_payload)
        errors = meta.validate()
        self.assertTrue(any("Level_A label quality must have verification_status == 'Verified'" in e for e in errors))

    def test_serialization_roundtrip(self):
        meta = FieldImageMetadata(**self.valid_payload)
        d = meta.to_dict()
        reconstructed = FieldImageMetadata.from_dict(d)
        self.assertEqual(meta.image_id, reconstructed.image_id)
        self.assertEqual(meta.label_quality, reconstructed.label_quality)


if __name__ == "__main__":
    unittest.main()
