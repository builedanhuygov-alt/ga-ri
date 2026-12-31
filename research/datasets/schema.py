"""
SafeFall Research Lab 1.0 — Standardized Dataset Metadata Schema.
Provides immutable, type-checked metadata definitions for multimodal fall detection datasets.
"""
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Dict, List, Optional, Any
import hashlib
import json


class ActivityCategory(str, Enum):
    FALL = "FALL"
    ADL = "ADL"


class FallState(str, Enum):
    NORMAL = "NORMAL"                # Baseline ADL posture
    FALLING = "FALLING"              # Active loss of balance and descent
    LYING_ON_FLOOR = "LYING_ON_FLOOR"# Post-fall prone/supine state on the ground
    RECOVERY = "RECOVERY"            # Attempting to stand back up


@dataclass(frozen=True)
class DatasetProvenance:
    """Official dataset origin, provenance and licensing metadata."""
    name: str
    official_name: str
    primary_citation: str
    license: str
    license_url: str
    official_source_url: str
    permitted_uses: List[str]
    is_commercial_allowed: bool
    total_subjects: int
    total_activities: int
    camera_views: List[str]
    native_fps: float
    native_resolution: str
    approx_full_size_gb: float
    approx_camera_only_size_gb: float


@dataclass
class FrameAnnotation:
    """Frame-level ground truth annotation."""
    frame_idx: int
    timestamp_sec: float
    is_fall: bool
    state: FallState
    activity_id: int
    confidence: float = 1.0


@dataclass
class RecordingMetadata:
    """Recording-level metadata representing one continuous trial sequence."""
    recording_id: str
    dataset_name: str
    subject_id: str
    activity_id: int
    activity_name: str
    category: ActivityCategory
    trial_id: int
    camera_id: str
    duration_sec: float
    num_frames: int
    fps: float
    rgb_path: Optional[str] = None
    depth_path: Optional[str] = None
    annotation_path: Optional[str] = None
    is_corrupt: bool = False
    corruption_reason: Optional[str] = None
    tags: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["category"] = self.category.value
        return d


@dataclass
class SplitManifest:
    """Subject-independent, reproducible partition manifest."""
    dataset_name: str
    split_strategy: str
    random_seed: int
    train_subjects: List[str]
    val_subjects: List[str]
    test_subjects: List[str]
    train_recordings: List[str]
    val_recordings: List[str]
    test_recordings: List[str]
    timestamp_utc: str
    metadata_hash: str = ""

    def __post_init__(self):
        if not self.metadata_hash:
            payload = json.dumps({
                "dataset": self.dataset_name,
                "strategy": self.split_strategy,
                "seed": self.random_seed,
                "train_sub": sorted(self.train_subjects),
                "val_sub": sorted(self.val_subjects),
                "test_sub": sorted(self.test_subjects),
                "train_rec": sorted(self.train_recordings),
                "val_rec": sorted(self.val_recordings),
                "test_rec": sorted(self.test_recordings),
            }, sort_keys=True)
            self.metadata_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
