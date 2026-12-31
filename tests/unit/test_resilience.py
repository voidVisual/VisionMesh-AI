from __future__ import annotations

import sys
import time
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "packages" / "schemas"))
sys.path.insert(0, str(ROOT / "services" / "gateway"))

from app import main as gw_main  # noqa: E402
from app.artifacts import LocalArtifactStore  # noqa: E402
from app.jobs import SQLiteJobStore  # noqa: E402
from visionmesh_schemas import JobState  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"


def test_overload_returns_429_when_inflight_cap_reached(monkeypatch):
    bus_bytes = (FIXTURES / "bus.jpg").read_bytes()
    monkeypatch.setattr(gw_main, "_ACTIVE_INFLIGHT", gw_main.settings.max_inflight_requests)
    client = TestClient(gw_main.app)
    resp = client.post(
        "/api/v1/inference/image",
        files={"file": ("bus.jpg", bus_bytes, "image/jpeg")},
        data={"models": "detect"},
    )
    assert resp.status_code == 429
    assert resp.json()["error"]["code"] == "CAPACITY_EXCEEDED"
    assert resp.json()["error"]["retryable"] is True


def test_mixed_five_model_failures_preserve_surviving_results():
    """Timeout + HTTP 500 + ConnectError must never erase the 2 successful sibling outputs."""
    bus_bytes = (FIXTURES / "bus.jpg").read_bytes()

    async def fake_post(url, **kwargs):
        u = str(url)
        if "segmentation" in u:
            raise httpx.ReadTimeout("slow")
        if "pose" in u:
            return httpx.Response(500, text="internal secret traceback /app/secret.py")
        if "obb" in u:
            raise httpx.ConnectError("container stopped")
        return httpx.Response(
            200,
            json={
                "model_version": "yolo11n-ok",
                "device": "cpu",
                "latency_ms": 35.0,
                "predictions": [],
                "artifact_id": "art_surviving",
            },
        )

    client = TestClient(gw_main.app)
    with patch.object(httpx.AsyncClient, "post", new=AsyncMock(side_effect=fake_post)):
        resp = client.post(
            "/api/v1/inference/image",
            files={"file": ("bus.jpg", bus_bytes, "image/jpeg")},
            data={"models": "detect,segmentation,pose,classification,obb"},
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "partial"
    assert body["results"]["detect"]["status"] == "ok"
    assert body["results"]["classification"]["status"] == "ok"
    assert body["results"]["segmentation"]["error"]["code"] == "SERVICE_TIMEOUT"
    assert body["results"]["pose"]["error"]["code"] == "SERVICE_HTTP_500"
    assert body["results"]["obb"]["error"]["code"] == "SERVICE_UNAVAILABLE"
    # Verify no internal traceback or filesystem path leaked in safe error messages
    raw_text = resp.text
    assert "/app/secret.py" not in raw_text
    assert "traceback" not in raw_text.lower()


def test_gateway_lifespan_marks_interrupted_jobs_failed_and_cleans_artifacts(tmp_path, monkeypatch):
    job_store = SQLiteJobStore(tmp_path / "jobs.sqlite3")
    j = job_store.create_job(["detect"], sampled_fps=5)
    job_store.update_progress(j.job_id, JobState.RUNNING, processed_frames=5, total_frames=20)

    art_store = LocalArtifactStore(tmp_path / "artifacts", ttl_seconds=0)
    art_id = art_store.save(b"stale", "image/jpeg")
    time.sleep(0.05)

    monkeypatch.setattr(gw_main, "JOBS", job_store)
    monkeypatch.setattr(gw_main, "ARTIFACTS", art_store)

    with TestClient(gw_main.app) as client:
        assert client.get("/health/ready").status_code == 200

    reloaded = job_store.get_job(j.job_id)
    assert reloaded is not None
    assert reloaded.status == JobState.FAILED
    assert reloaded.error is not None
    assert reloaded.error.code == "INTERRUPTED_BY_RESTART"
    assert art_store.get(art_id) is None


def test_compose_network_and_loopback_hardening():
    compose_text = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "internal: true" in compose_text
    assert '"127.0.0.1:3000:3000"' in compose_text
    assert '"127.0.0.1:8000:8000"' in compose_text
    assert "healthcheck:" in compose_text
    assert "mem_limit:" in compose_text
    assert "restart: unless-stopped" in compose_text
