from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "packages" / "schemas"))
sys.path.insert(0, str(ROOT / "services" / "gateway"))

from app.main import app  # noqa: E402

client = TestClient(app)


def test_gateway_live_and_ready():
    live = client.get("/health/live")
    assert live.status_code == 200
    assert live.json()["status"] == "live"

    ready = client.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready"
    assert ready.json()["details"]["registered_models"] == 5


def test_models_registry_hides_internal_urls():
    resp = client.get("/api/v1/models")
    assert resp.status_code == 200
    models = resp.json()["models"]
    assert len(models) == 5
    ids = {m["id"] for m in models}
    assert ids == {"detect", "segmentation", "pose", "classification", "obb"}
    for m in models:
        assert "service_url" not in m
        assert "weight" in m
        assert m["imgsz"] > 0


def test_models_health_isolates_unreachable_services():
    """Gateway /health/ready stays 200 even if all 5 workers are unreachable."""
    with patch.object(
        httpx.AsyncClient,
        "get",
        new=AsyncMock(side_effect=httpx.ConnectError("connection refused")),
    ):
        health = client.get("/api/v1/models/health")
        assert health.status_code == 200
        models = health.json()["models"]
        assert len(models) == 5
        for info in models.values():
            assert info["ready"] is False
            assert info["error"] == "UNAVAILABLE"

        # Gateway itself must remain ready independent of model failures
        ready = client.get("/health/ready")
        assert ready.status_code == 200
        assert ready.json()["status"] == "ready"


def test_models_health_handles_non_200_worker():
    mock_resp = httpx.Response(status_code=503)
    with patch.object(
        httpx.AsyncClient,
        "get",
        new=AsyncMock(return_value=mock_resp),
    ):
        health = client.get("/api/v1/models/health")
        assert health.status_code == 200
        for info in health.json()["models"].values():
            assert info["ready"] is False
            assert info["error"] == "HTTP_503"
