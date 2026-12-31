"""
SafeFall Research Lab 1.0 — Dataset Adapters & Schema Definitions.
"""
from research.datasets.schema import (
    DatasetProvenance,
    RecordingMetadata,
    FrameAnnotation,
    SplitManifest,
    ActivityCategory,
    FallState
)
from research.datasets.up_fall_adapter import UPFallAdapter
from research.datasets.ur_fall_adapter import URFallAdapter
from research.datasets.leakage_auditor import DataLeakageAuditor
from research.datasets.colab_runner import ColabFeasibilityManager
from research.datasets.metrics import FallDetectionMetrics

__all__ = [
    "DatasetProvenance",
    "RecordingMetadata",
    "FrameAnnotation",
    "SplitManifest",
    "ActivityCategory",
    "FallState",
    "UPFallAdapter",
    "URFallAdapter",
    "DataLeakageAuditor",
    "ColabFeasibilityManager",
    "FallDetectionMetrics"
]
