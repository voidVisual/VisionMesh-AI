from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field


SCHEMA_VERSION = "1.0.0"


class ModelId(str, Enum):
    DETECT = "detect"
    SEGMENTATION = "segmentation"
    POSE = "pose"
    CLASSIFICATION = "classification"
    OBB = "obb"


class OverallStatus(str, Enum):
    OK = "ok"
    PARTIAL = "partial"
    ERROR = "error"


class ModelRunStatus(str, Enum):
    OK = "ok"
    ERROR = "error"


class JobState(str, Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"


class SafeError(BaseModel):
    """Structured error envelope with no stack traces or internal host paths."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(..., min_length=1, max_length=64)
    message: str = Field(..., min_length=1, max_length=512)
    retryable: bool = False


class DetectionPrediction(BaseModel):
    label: str
    class_id: int = Field(..., ge=0)
    score: float = Field(..., ge=0.0, le=1.0)
    bbox_xyxy: Tuple[float, float, float, float]


class SegmentationPrediction(BaseModel):
    label: str
    class_id: int = Field(..., ge=0)
    score: float = Field(..., ge=0.0, le=1.0)
    bbox_xyxy: Tuple[float, float, float, float]
    mask_polygon: List[Tuple[float, float]] = Field(default_factory=list)


class Keypoint(BaseModel):
    name: str
    x: float
    y: float
    conf: float = Field(..., ge=0.0, le=1.0)


class PosePrediction(BaseModel):
    label: str = "person"
    score: float = Field(..., ge=0.0, le=1.0)
    bbox_xyxy: Tuple[float, float, float, float]
    keypoints: List[Keypoint] = Field(default_factory=list)


class ClassificationPrediction(BaseModel):
    rank: int = Field(..., ge=1)
    label: str
    class_id: int = Field(..., ge=0)
    score: float = Field(..., ge=0.0, le=1.0)


class ObbPrediction(BaseModel):
    label: str
    class_id: int = Field(..., ge=0)
    score: float = Field(..., ge=0.0, le=1.0)
    corners_xy: Tuple[
        Tuple[float, float],
        Tuple[float, float],
        Tuple[float, float],
        Tuple[float, float],
    ]
    angle_deg: float


class ModelResult(BaseModel):
    """Per-model outcome. Empty predictions list with status=ok is valid (not failure)."""

    model_config = ConfigDict(extra="forbid", protected_namespaces=())

    status: ModelRunStatus
    model_version: str
    device: str = "cpu"
    latency_ms: float = Field(..., ge=0.0)
    predictions: Optional[List[Any]] = None
    artifact_id: Optional[str] = None
    error: Optional[SafeError] = None


class AggregateResponse(BaseModel):
    """Unified gateway response envelope preserving partial success."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = SCHEMA_VERSION
    request_id: str = Field(..., min_length=1)
    status: OverallStatus
    media_type: str
    total_latency_ms: float = Field(..., ge=0.0)
    results: Dict[str, ModelResult]


class ModelRegistryEntry(BaseModel):
    id: ModelId
    task: str
    weight: str
    imgsz: int = Field(..., gt=0)
    service_url: str
    enabled: bool = True


class ModelHealthEntry(BaseModel):
    id: ModelId
    ready: bool
    latency_ms: Optional[float] = Field(default=None, ge=0.0)
    error: Optional[str] = None


class JobStatusResponse(BaseModel):
    job_id: str
    status: JobState
    sampled_fps: int = Field(..., gt=0)
    processed_frames: int = Field(default=0, ge=0)
    total_frames: int = Field(default=0, ge=0)
    progress_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    error: Optional[SafeError] = None


class HealthLiveResponse(BaseModel):
    status: Literal["live"] = "live"
    service: str


class HealthReadyResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    service: str
    registry_loaded: bool = True
    details: Dict[str, Any] = Field(default_factory=dict)


def deduplicate_model_ids(raw_ids: List[str]) -> List[ModelId]:
    """Validate and deduplicate model IDs preserving order."""
    if not raw_ids:
        raise ValueError("At least one model ID must be selected.")
    seen = set()
    resolved: List[ModelId] = []
    for item in raw_ids:
        key = item.strip().lower()
        if not key:
            continue
        try:
            model_id = ModelId(key)
        except ValueError as exc:
            raise ValueError(f"Unknown model ID: {item}") from exc
        if model_id not in seen:
            seen.add(model_id)
            resolved.append(model_id)
    if not resolved:
        raise ValueError("At least one valid model ID must be selected.")
    return resolved


def compute_overall_status(results: Dict[str, ModelResult]) -> OverallStatus:
    """Compute aggregate status while preserving partial success."""
    if not results:
        return OverallStatus.ERROR
    ok_count = sum(1 for r in results.values() if r.status == ModelRunStatus.OK)
    if ok_count == len(results):
        return OverallStatus.OK
    if ok_count == 0:
        return OverallStatus.ERROR
    return OverallStatus.PARTIAL
