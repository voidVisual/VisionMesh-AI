from __future__ import annotations

import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "packages" / "schemas"))

from visionmesh_schemas import (  # noqa: E402
    AggregateResponse,
    ClassificationPrediction,
    DetectionPrediction,
    JobState,
    JobStatusResponse,
    ModelId,
    ModelResult,
    ModelRunStatus,
    ObbPrediction,
    OverallStatus,
    PosePrediction,
    SafeError,
    SegmentationPrediction,
    compute_overall_status,
    deduplicate_model_ids,
)


def test_deduplicate_model_ids_preserves_order():
    result = deduplicate_model_ids(["detect", "pose", "DETECT", " obb ", "Pose"])
    assert result == [ModelId.DETECT, ModelId.POSE, ModelId.OBB]


@pytest.mark.parametrize(
    "bad_input",
    [
        [],
        ["", "   "],
        ["unknown_model"],
        ["detect", "invalid"],
    ],
)
def test_deduplicate_rejects_empty_blank_and_unknown(bad_input):
    with pytest.raises(ValueError):
        deduplicate_model_ids(bad_input)


def test_partial_success_envelope():
    results = {
        "detect": ModelResult(
            status=ModelRunStatus.OK,
            model_version="yolo11n.pt",
            device="cpu",
            latency_ms=42.5,
            predictions=[
                DetectionPrediction(
                    label="person", class_id=0, score=0.91, bbox_xyxy=(10, 20, 100, 200)
                ).model_dump()
            ],
            artifact_id="art_det_001",
        ),
        "obb": ModelResult(
            status=ModelRunStatus.ERROR,
            model_version="yolo11n-obb.pt",
            device="cpu",
            latency_ms=30000.0,
            error=SafeError(
                code="SERVICE_TIMEOUT",
                message="Model service exceeded 30s deadline.",
                retryable=True,
            ),
        ),
    }
    status = compute_overall_status(results)
    assert status == OverallStatus.PARTIAL

    env = AggregateResponse(
        request_id="req_test_001",
        status=status,
        media_type="image/jpeg",
        total_latency_ms=30010.0,
        results=results,
    )
    assert env.results["detect"].artifact_id == "art_det_001"
    assert env.results["obb"].error is not None
    assert env.results["obb"].error.code == "SERVICE_TIMEOUT"


def test_compute_overall_status_all_error_and_empty_dict():
    assert compute_overall_status({}) == OverallStatus.ERROR
    all_err = {
        "detect": ModelResult(
            status=ModelRunStatus.ERROR,
            model_version="yolo11n.pt",
            latency_ms=5.0,
            error=SafeError(code="UNAVAILABLE", message="Down", retryable=True),
        )
    }
    assert compute_overall_status(all_err) == OverallStatus.ERROR


def test_empty_valid_prediction_is_ok_not_error():
    results = {
        "obb": ModelResult(
            status=ModelRunStatus.OK,
            model_version="yolo11n-obb.pt",
            device="cpu",
            latency_ms=88.0,
            predictions=[],
            artifact_id="art_obb_empty",
        )
    }
    assert compute_overall_status(results) == OverallStatus.OK


def test_safe_error_forbids_extra_and_empty_fields():
    with pytest.raises(ValidationError):
        SafeError(code="", message="msg")
    with pytest.raises(ValidationError):
        SafeError(code="ERR", message="msg", traceback="secret stack trace")


@pytest.mark.parametrize("bad_score", [-0.01, 1.01, 2.0])
def test_detection_rejects_out_of_bounds_score(bad_score):
    with pytest.raises(ValidationError):
        DetectionPrediction(
            label="person", class_id=0, score=bad_score, bbox_xyxy=(0, 0, 10, 10)
        )


def test_negative_latency_and_class_id_rejected():
    with pytest.raises(ValidationError):
        DetectionPrediction(label="x", class_id=-1, score=0.5, bbox_xyxy=(0, 0, 1, 1))
    with pytest.raises(ValidationError):
        ModelResult(status=ModelRunStatus.OK, model_version="v1", latency_ms=-1.0)


def test_job_status_bounds():
    job = JobStatusResponse(
        job_id="job_123",
        status=JobState.RUNNING,
        sampled_fps=5,
        processed_frames=25,
        total_frames=50,
        progress_pct=50.0,
    )
    assert job.progress_pct == 50.0
    with pytest.raises(ValidationError):
        JobStatusResponse(
            job_id="job_123",
            status=JobState.QUEUED,
            sampled_fps=0,
        )
    with pytest.raises(ValidationError):
        JobStatusResponse(
            job_id="job_123",
            status=JobState.RUNNING,
            sampled_fps=5,
            progress_pct=150.0,
        )


def test_task_prediction_models_validate():
    seg = SegmentationPrediction(
        label="car",
        class_id=2,
        score=0.88,
        bbox_xyxy=(1, 2, 30, 40),
        mask_polygon=[(1, 2), (30, 2), (30, 40)],
    )
    pose = PosePrediction(
        score=0.92,
        bbox_xyxy=(5, 5, 50, 150),
        keypoints=[{"name": "nose", "x": 25.0, "y": 20.0, "conf": 0.99}],
    )
    cls_pred = ClassificationPrediction(rank=1, label="bus", class_id=654, score=0.77)
    obb = ObbPrediction(
        label="plane",
        class_id=0,
        score=0.84,
        corners_xy=((1, 1), (10, 2), (9, 12), (0, 11)),
        angle_deg=-12.5,
    )
    assert seg.class_id == 2
    assert pose.keypoints[0].name == "nose"
    assert cls_pred.rank == 1
    assert obb.angle_deg == -12.5
