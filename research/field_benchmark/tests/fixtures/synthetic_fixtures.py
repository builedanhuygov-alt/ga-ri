"""
GARI Field Benchmark — Synthetic Test Fixtures Module.
DISCLAIMER: These synthetic fixtures are STRICTLY FOR UNIT TESTING PIPELINE CODE.
THEY DO NOT REPRESENT REAL AGRICULTURAL FIELD DATA AND MUST NEVER BE USED IN FIELD ACCURACY CLAIMS.
"""

import os
import tempfile
import numpy as np
from PIL import Image

FIXTURE_TAG = "SYNTHETIC_TEST_FIXTURE_ONLY_DO_NOT_USE_AS_FIELD_DATA"


def create_synthetic_image(output_path: str, color: tuple = (34, 139, 34), size: tuple = (224, 224)) -> str:
    """Creates a simple synthetic colored square image file for pipeline unit testing."""
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    img = Image.new("RGB", size, color=color)
    img.save(output_path, "JPEG")
    return output_path


def get_mock_synthetic_manifest_records(temp_dir: str) -> list:
    """Generates mock synthetic records for unit testing data loaders, leak detectors, and metrics."""
    img1 = create_synthetic_image(os.path.join(temp_dir, "syn_corn_01.jpg"), (40, 160, 40))
    img2 = create_synthetic_image(os.path.join(temp_dir, "syn_corn_02.jpg"), (50, 170, 50))
    img3 = create_synthetic_image(os.path.join(temp_dir, "syn_tomato_01.jpg"), (60, 180, 60))
    img4 = create_synthetic_image(os.path.join(temp_dir, "syn_tomato_02.jpg"), (70, 190, 70))

    return [
        {
            "image_id": "SYN_CORN_DEV_01",
            "crop_species": "Corn",
            "disease_label": "Healthy",
            "disease_label_vi": "Khỏe mạnh",
            "disease_status": "Healthy",
            "label_quality": "Level_A",
            "ground_truth_source": "SYNTHETIC_TEST_FIXTURE",
            "verification_status": "Verified",
            "collection_location_id": "LOC_DEV_01",
            "collection_session_id": "SES_DEV_01",
            "capture_date": "2026-11-20",
            "lighting_condition": "Direct_Sunlight",
            "background_condition": "In_Situ_Foliage",
            "camera_device": "Synthetic_Device",
            "image_quality": "High",
            "leaf_visibility": "Single_Clean_Leaf",
            "annotation_notes": FIXTURE_TAG,
            "consent_status": "Consented_Public_Research",
            "split": "Development",
            "file_path": img1,
            "sha256_hash": "a" * 64,
            "specimen_id": "SPECIMEN_DEV_01"
        },
        {
            "image_id": "SYN_CORN_DEV_02",
            "crop_species": "Corn",
            "disease_label": "Healthy",
            "disease_label_vi": "Khỏe mạnh",
            "disease_status": "Healthy",
            "label_quality": "Level_A",
            "ground_truth_source": "SYNTHETIC_TEST_FIXTURE",
            "verification_status": "Verified",
            "collection_location_id": "LOC_DEV_01",
            "collection_session_id": "SES_DEV_01",
            "capture_date": "2026-11-20",
            "lighting_condition": "Overcast_Diffused",
            "background_condition": "Complex_Soil_Weeds",
            "camera_device": "Synthetic_Device",
            "image_quality": "High",
            "leaf_visibility": "Single_Clean_Leaf",
            "annotation_notes": FIXTURE_TAG,
            "consent_status": "Consented_Public_Research",
            "split": "Development",
            "file_path": img2,
            "sha256_hash": "b" * 64,
            "specimen_id": "SPECIMEN_DEV_02"
        },
        {
            "image_id": "SYN_TOMATO_TEST_01",
            "crop_species": "Tomato",
            "disease_label": "Tomato_Bacterial_Spot",
            "disease_label_vi": "Đốm vi khuẩn cà chua",
            "disease_status": "Confirmed_Disease",
            "label_quality": "Level_A",
            "ground_truth_source": "SYNTHETIC_TEST_FIXTURE",
            "verification_status": "Verified",
            "collection_location_id": "LOC_BLIND_02",
            "collection_session_id": "SES_BLIND_02",
            "capture_date": "2026-11-20",
            "lighting_condition": "Shade",
            "background_condition": "In_Situ_Foliage",
            "camera_device": "Synthetic_Device",
            "image_quality": "Medium",
            "leaf_visibility": "Partially_Occluded",
            "annotation_notes": FIXTURE_TAG,
            "consent_status": "Consented_Public_Research",
            "split": "Blind_Test",
            "file_path": img3,
            "sha256_hash": "c" * 64,
            "specimen_id": "SPECIMEN_BLIND_01"
        },
        {
            "image_id": "SYN_TOMATO_TEST_02",
            "crop_species": "Tomato",
            "disease_label": "Tomato_Early_Blight",
            "disease_label_vi": "Bệnh đốm vòng cà chua",
            "disease_status": "Confirmed_Disease",
            "label_quality": "Level_A",
            "ground_truth_source": "SYNTHETIC_TEST_FIXTURE",
            "verification_status": "Verified",
            "collection_location_id": "LOC_BLIND_02",
            "collection_session_id": "SES_BLIND_02",
            "capture_date": "2026-11-20",
            "lighting_condition": "Golden_Hour",
            "background_condition": "In_Situ_Foliage",
            "camera_device": "Synthetic_Device",
            "image_quality": "High",
            "leaf_visibility": "Single_Clean_Leaf",
            "annotation_notes": FIXTURE_TAG,
            "consent_status": "Consented_Public_Research",
            "split": "Blind_Test",
            "file_path": img4,
            "sha256_hash": "d" * 64,
            "specimen_id": "SPECIMEN_BLIND_02"
        }
    ]
