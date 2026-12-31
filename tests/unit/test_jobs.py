from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "packages" / "schemas"))
sys.path.insert(0, str(ROOT / "services" / "gateway"))

from app import main as gw_main  # noqa: E402
from app.jobs import SQLiteJobStore  # noqa: E402
from app.validation import MediaValidationError, validate_video_bytes  # noqa: E402
from visionmesh_schemas import JobState  # noqa: E402
import pytest  # noqa: E402

FAKE_MP4 = b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2mp41"


def test_video_validation_rejects_empty_oversized_and_spoofed():
    with pytest.raises(MediaValidationError) as exc:
        validate_video_bytes(b"", max_bytes=1024)
    assert exc.value.status_code == 422

    with pytest.raises(MediaValidationError) as exc2:
        validate_video_bytes(FAKE_MP4, max_bytes=8)
    assert exc2.value.status_code == 413

    with pytest.raises(MediaValidationError) as exc3:
        validate_video_bytes(b"not an mp4 file header", max_bytes=1024)
    assert exc3.value.status_code == 415


def test_sqlite_job_lifecycle_and_restart_recovery(tmp_path):
    store = SQLiteJobStore(tmp_path / "jobs.sqlite3")
    assert store.has_active_job() is False

    job = store.create_job(model_ids=["detect", "pose"], sampled_fps=5)
    assert job.status == JobState.QUEUED
    assert store.has_active_job() is True

    store.update_progress(job.job_id, JobState.RUNNING, processed_frames=10, total_frames=40)
    fetched = store.get_job(job.job_id)
    assert fetched is not None
    assert fetched.progress_pct == 25.0

    # Simulate gateway restart while RUNNING -> marked FAILED
    changed = store.mark_interrupted_jobs_failed()
    assert changed == 1
    after = store.get_job(job.job_id)
    assert after is not None
    assert after.status == JobState.FAILED
    assert after.error is not None
    assert after.error.code == "INTERRUPTED_BY_RESTART"
    assert store.has_active_job() is False


def test_video_endpoint_202_queue_limit_and_409_results(tmp_path, monkeypatch):
    from unittest.mock import AsyncMock

    store = SQLiteJobStore(tmp_path / "jobs.sqlite3")
    monkeypatch.setattr(gw_main, "JOBS", store)
    monkeypatch.setattr(gw_main, "run_video_job", AsyncMock())
    client = TestClient(gw_main.app)

    r1 = client.post(
        "/api/v1/inference/video",
        files={"file": ("clip.mp4", FAKE_MP4, "video/mp4")},
        data={"models": "detect,pose"},
    )
    assert r1.status_code == 202
    job_id = r1.json()["job_id"]
    assert r1.json()["sampled_fps"] == 24
    assert r1.json()["max_frames"] == 30

    # Invalid video params rejected cleanly with 400
    r_bad = client.post(
        "/api/v1/inference/video",
        files={"file": ("clip_bad.mp4", FAKE_MP4, "video/mp4")},
        data={"models": "detect", "output_fps": "60"},
    )
    assert r_bad.status_code == 400
    assert r_bad.json()["error"]["code"] == "INVALID_VIDEO_PARAMS"

    # Second concurrent video job rejected with 429 (limit: 1)
    r2 = client.post(
        "/api/v1/inference/video",
        files={"file": ("clip2.mp4", FAKE_MP4, "video/mp4")},
        data={"models": "detect"},
    )
    assert r2.status_code == 429
    assert r2.json()["error"]["code"] == "VIDEO_QUEUE_FULL"

    # Fetching results before completion -> 409
    r_res = client.get(f"/api/v1/jobs/{job_id}/results")
    assert r_res.status_code == 409

    # Unknown job -> 404
    assert client.get("/api/v1/jobs/job_missing").status_code == 404

    # Complete job -> results readable
    store.update_progress(
        job_id,
        JobState.COMPLETED,
        processed_frames=20,
        total_frames=20,
        results={"detect": {"status": "ok", "artifact_id": "art_vid_01"}},
    )
    done = client.get(f"/api/v1/jobs/{job_id}/results")
    assert done.status_code == 200
    assert done.json()["status"] == "COMPLETED"
    assert done.json()["results"]["detect"]["artifact_id"] == "art_vid_01"
