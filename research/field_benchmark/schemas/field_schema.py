"""
GARI Field Benchmark — Standardized Field Dataset Metadata Schema.
Provides strict dataclasses, enums, and validators for agricultural field image metadata.
"""

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Dict, List, Optional, Any, Tuple
import datetime
import re
import json
import hashlib


class DiseaseStatus(str, Enum):
    HEALTHY = "Healthy"
    CONFIRMED_DISEASE = "Confirmed_Disease"
    UNKNOWN = "Unknown"
    MULTIPLE_CONDITIONS = "Multiple_Conditions"
    UNCERTAIN = "Uncertain"


class LabelQualityLevel(str, Enum):
    LEVEL_A = "Level_A"  # Lab confirmed (PCR/ELISA) or dual expert consensus
    LEVEL_B = "Level_B"  # Single agronomist / extension officer visual ID
    LEVEL_C = "Level_C"  # Farmer or collector unverified self-report


class VerificationStatus(str, Enum):
    VERIFIED = "Verified"
    TENTATIVE = "Tentative"
    UNVERIFIED = "Unverified"


class LightingCondition(str, Enum):
    DIRECT_SUNLIGHT = "Direct_Sunlight"
    OVERCAST_DIFFUSED = "Overcast_Diffused"
    SHADE = "Shade"
    GOLDEN_HOUR = "Golden_Hour"
    ARTIFICIAL_INDOOR = "Artificial_Indoor"
    BACKLIT = "Backlit"


class BackgroundCondition(str, Enum):
    COMPLEX_SOIL_WEEDS = "Complex_Soil_Weeds"
    IN_SITU_FOLIAGE = "In_Situ_Foliage"
    HAND_HELD = "Hand_Held"
    WHITE_BOARD = "White_Board"
    PLAIN_BACKDROP = "Plain_Backdrop"


class ImageQuality(str, Enum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW_BLUR = "Low_Blur"
    UNDER_OVER_EXPOSED = "Under_Over_Exposed"


class LeafVisibility(str, Enum):
    SINGLE_CLEAN_LEAF = "Single_Clean_Leaf"
    PARTIALLY_OCCLUDED = "Partially_Occluded"
    CLUSTERED_CANOPY = "Clustered_Canopy"
    EXTREME_CLOSE_UP = "Extreme_Close_Up"


class ConsentStatus(str, Enum):
    CONSENTED_PUBLIC_RESEARCH = "Consented_Public_Research"
    FARM_OWNER_PERMITTED = "Farm_Owner_Permitted"
    PROPRIETARY_RESTRICTED = "Proprietary_Restricted"


class DatasetSplit(str, Enum):
    DEVELOPMENT = "Development"
    VALIDATION = "Validation"
    BLIND_TEST = "Blind_Test"


@dataclass
class FieldImageMetadata:
    """Canonical metadata record for an in-the-wild agricultural field image."""
    image_id: str
    crop_species: str
    disease_label: str
    disease_label_vi: str
    disease_status: DiseaseStatus
    label_quality: LabelQualityLevel
    ground_truth_source: str
    verification_status: VerificationStatus
    collection_location_id: str
    collection_session_id: str
    capture_date: str  # YYYY-MM-DD
    lighting_condition: LightingCondition
    background_condition: BackgroundCondition
    camera_device: str
    image_quality: ImageQuality
    leaf_visibility: LeafVisibility
    annotation_notes: str = ""
    consent_status: ConsentStatus = ConsentStatus.CONSENTED_PUBLIC_RESEARCH
    split: DatasetSplit = DatasetSplit.BLIND_TEST
    file_path: Optional[str] = None
    sha256_hash: Optional[str] = None
    specimen_id: Optional[str] = None  # Specific plant individual if tracked

    def validate(self) -> List[str]:
        """Validate all fields and return a list of validation error strings."""
        errors: List[str] = []
        
        # image_id check
        if not self.image_id or not re.match(r"^[A-Za-z0-9_\-]+$", self.image_id):
            errors.append(f"Invalid image_id '{self.image_id}': must be non-empty alphanumeric with _ or -")

        # crop_species check
        if not self.crop_species or len(self.crop_species.strip()) == 0:
            errors.append("crop_species cannot be empty")

        # disease_label check
        if not self.disease_label or len(self.disease_label.strip()) == 0:
            errors.append("disease_label cannot be empty")

        # capture_date format
        try:
            datetime.date.fromisoformat(self.capture_date)
        except (ValueError, TypeError):
            errors.append(f"capture_date '{self.capture_date}' must be in YYYY-MM-DD ISO format")

        # Quality vs Verification consistency rule
        if self.label_quality == LabelQualityLevel.LEVEL_A and self.verification_status != VerificationStatus.VERIFIED:
            errors.append("Level_A label quality must have verification_status == 'Verified'")

        # Unknown / Uncertain status checks
        if self.disease_status in (DiseaseStatus.UNKNOWN, DiseaseStatus.UNCERTAIN):
            if self.label_quality == LabelQualityLevel.LEVEL_A:
                errors.append("Level_A quality cannot be assigned to Unknown or Uncertain condition")

        return errors

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["disease_status"] = self.disease_status.value
        d["label_quality"] = self.label_quality.value
        d["verification_status"] = self.verification_status.value
        d["lighting_condition"] = self.lighting_condition.value
        d["background_condition"] = self.background_condition.value
        d["image_quality"] = self.image_quality.value
        d["leaf_visibility"] = self.leaf_visibility.value
        d["consent_status"] = self.consent_status.value
        d["split"] = self.split.value
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "FieldImageMetadata":
        payload = dict(data)
        payload["disease_status"] = DiseaseStatus(payload["disease_status"])
        payload["label_quality"] = LabelQualityLevel(payload.get("label_quality", "Level_C"))
        payload["verification_status"] = VerificationStatus(payload["verification_status"])
        payload["lighting_condition"] = LightingCondition(payload["lighting_condition"])
        payload["background_condition"] = BackgroundCondition(payload["background_condition"])
        payload["image_quality"] = ImageQuality(payload["image_quality"])
        payload["leaf_visibility"] = LeafVisibility(payload["leaf_visibility"])
        payload["consent_status"] = ConsentStatus(payload.get("consent_status", "Consented_Public_Research"))
        payload["split"] = DatasetSplit(payload.get("split", "Blind_Test"))
        return cls(**payload)
