"""
Unit Test: Missing Labels and Unknown/Uncertain Status Handling.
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
    LeafVisibility
)


class TestMissingLabels(unittest.TestCase):

    def setUp(self):
        self.base_payload = {
            "image_id": "IMG_LABEL_001",
            "crop_species": "Pepper",
            "disease_label": "Pepper_Healthy",
            "disease_label_vi": "Khỏe mạnh",
            "disease_status": DiseaseStatus.HEALTHY,
            "label_quality": LabelQualityLevel.LEVEL_B,
            "ground_truth_source": "Extension_Visual",
            "verification_status": VerificationStatus.TENTATIVE,
            "collection_location_id": "VN_GLI_01",
            "collection_session_id": "SES_01",
            "capture_date": "2026-11-20",
            "lighting_condition": LightingCondition.SHADE,
            "background_condition": BackgroundCondition.IN_SITU_FOLIAGE,
            "camera_device": "iPhone13",
            "image_quality": ImageQuality.MEDIUM,
            "leaf_visibility": LeafVisibility.SINGLE_CLEAN_LEAF
        }

    def test_empty_disease_label_rejected(self):
        self.base_payload["disease_label"] = "   "
        meta = FieldImageMetadata(**self.base_payload)
        errors = meta.validate()
        self.assertTrue(any("disease_label cannot be empty" in e for e in errors))

    def test_empty_crop_species_rejected(self):
        self.base_payload["crop_species"] = ""
        meta = FieldImageMetadata(**self.base_payload)
        errors = meta.validate()
        self.assertTrue(any("crop_species cannot be empty" in e for e in errors))

    def test_unknown_condition_cannot_be_level_a(self):
        self.base_payload["disease_status"] = DiseaseStatus.UNKNOWN
        self.base_payload["label_quality"] = LabelQualityLevel.LEVEL_A
        self.base_payload["verification_status"] = VerificationStatus.VERIFIED
        meta = FieldImageMetadata(**self.base_payload)
        errors = meta.validate()
        self.assertTrue(any("Level_A quality cannot be assigned to Unknown or Uncertain condition" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
