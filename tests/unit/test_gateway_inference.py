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

FIXTURES = ROOT / "tests" / "fixtures"
client = TestClient(app)


def test_inference_rejects_bad_selection_and_threshold():
    bus_bytes = (FIXTURES / "bus.jpg").read_bytes()
    r_unknown = client.post(
        "/api/v1/inference/image",
        files={"file": ("bus.jpg", bus_bytes, "image/jpeg")},
        data={"models": "nonexistent"},
    )
    assert r_unknown.status_code == 400
    assert r_unknown.json()["error"]["code"] == "INVALID_SELECTION"

    r_conf = client.post(
        "/api/v1/inference/image",
        files={"file": ("bus.jpg", bus_bytes, "image/jpeg")},
        data={"models": "detect", "confidence": "1.5"},
    )
    assert r_conf.status_code == 400
    assert r_conf.json()["error"]["code"] == "INVALID_THRESHOLD"


def test_inference_rejects_spoofed_media_415():
    resp = client.post(
        "/api/v1/inference/image",
        files={"file": ("fake.jpg", b"%PDF-1.7 spoofed", "image/jpeg")},
        data={"models": "detect"},
    )
    assert resp.status_code == 415
    assert resp.json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"


def test_inference_deduplicates_and_returns_ok():
    bus_bytes = (FIXTURES / "bus.jpg").read_bytes()
    mock_ok = httpx.Response(
        200,
        json={
            "model_version": "yolo11n.pt",
            "device": "cpu",
            "latency_ms": 48.2,
            "predictions": [{"label": "bus", "class_id": 5, "score": 0.94}],
            "artifact_id": "art_det_abc123",
        },
    )
    mock_post = AsyncMock(return_value=mock_ok)
    with patch.object(httpx.AsyncClient, "post", new=mock_post):
        resp = client.post(
            "/api/v1/inference/image",
            files={"file": ("bus.jpg", bus_bytes, "image/jpeg")},
            data={"models": "detect,DETECT,detect"},
        )
    assert resp.status_code == 200
    assert mock_post.await_count == 1  # deduplicated: invoked exactly once!
    body = resp.json()
    assert body["status"] == "ok"
    assert body["results"]["detect"]["artifact_id"] == "art_det_abc123"


def test_inference_partial_success_on_timeout():
    bus_bytes = (FIXTURES / "bus.jpg").read_bytes()

    async def fake_post(url, **kwargs):
        if "obb" in str(url):
            raise httpx.ReadTimeout("timeout")
        return httpx.Response(
            200,
            json={
                "model_version": "yolo11n.pt",
                "device": "cpu",
                "latency_ms": 50.0,
                "predictions": [],
                "artifact_id": "art_det_ok",
            },
        )

    with patch.object(httpx.AsyncClient, "post", new=AsyncMock(side_effect=fake_post)):
        resp = client.post(
            "/api/v1/inference/image",
            files={"file": ("bus.jpg", bus_bytes, "image/jpeg")},
            data={"models": "detect,obb"},
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "partial"
    assert body["results"]["detect"]["status"] == "ok"
    assert body["results"]["obb"]["status"] == "error"
    assert body["results"]["obb"]["error"]["code"] == "SERVICE_TIMEOUT"


def test_inference_returns_503_when_all_services_unavailable():
    bus_bytes = (FIXTURES / "bus.jpg").read_bytes()
    with patch.object(
        httpx.AsyncClient,
        "post",
        new=AsyncMock(side_effect=httpx.ConnectError("refused")),
    ):
        resp = client.post(
            "/api/v1/inference/image",
            files={"file": ("bus.jpg", bus_bytes, "image/jpeg")},
            data={"models": "detect,pose"},
        )
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "NO_MODELS_AVAILABLE"


def test_artifact_endpoint_404_on_missing():
    resp = client.get("/api/v1/artifacts/nonexistent_123456")
    assert resp.status_code == 404


def test_three_model_fanout_partial_success_on_http_500():
    """VM-012: 3 tasks invoked concurrently; segmentation 500 preserves detect & pose."""
    bus_bytes = (FIXTURES / "bus.jpg").read_bytes()
    called_urls = []

    async def fake_post(url, **kwargs):
        url_str = str(url)
        called_urls.append(url_str)
        if "segmentation" in url_str:
            return httpx.Response(500, json={"error": "boom"})
        return httpx.Response(
            200,
            json={
                "model_version": "yolo11n.pt",
                "device": "cpu",
                "latency_ms": 55.0,
                "predictions": [],
                "artifact_id": "art_ok",
            },
        )

    with patch.object(httpx.AsyncClient, "post", new=AsyncMock(side_effect=fake_post)):
        resp = client.post(
            "/api/v1/inference/image",
            files={"file": ("bus.jpg", bus_bytes, "image/jpeg")},
            data={"models": "detect,segmentation,pose"},
        )
    assert resp.status_code == 200
    assert len(called_urls) == 3
    body = resp.json()
    assert body["status"] == "partial"
    assert body["results"]["detect"]["status"] == "ok"
    assert body["results"]["pose"]["status"] == "ok"
    assert body["results"]["segmentation"]["status"] == "error"
    assert body["results"]["segmentation"]["error"]["code"] == "SERVICE_HTTP_500"
    assert body["results"]["segmentation"]["error"]["retryable"] is True


def test_five_model_fanout_full_success():
    """VM-015: all five services invoked concurrently and aggregated into one envelope."""
    bus_bytes = (FIXTURES / "bus.jpg").read_bytes()
    called_urls = []

    async def fake_post(url, **kwargs):
        called_urls.append(str(url))
        return httpx.Response(
            200,
            json={
                "model_version": "yolo11n-variant",
                "device": "cpu",
                "latency_ms": 40.0,
                "predictions": [],
                "artifact_id": "art_ok",
            },
        )

    with patch.object(httpx.AsyncClient, "post", new=AsyncMock(side_effect=fake_post)):
        resp = client.post(
            "/api/v1/inference/image",
            files={"file": ("bus.jpg", bus_bytes, "image/jpeg")},
            data={"models": "detect,segmentation,pose,classification,obb"},
        )
    assert resp.status_code == 200
    assert len(called_urls) == 5
    body = resp.json()
    assert body["status"] == "ok"
    assert set(body["results"].keys()) == {"detect", "segmentation", "pose", "classification", "obb"}
