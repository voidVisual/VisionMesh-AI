from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Tuple

from fastapi.testclient import TestClient
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "packages" / "schemas"))
sys.path.insert(0, str(ROOT / "services" / "detect"))

from app.detector import render_detection_overlay  # noqa: E402
from app.main import app, set_detector  # noqa: E402
from visionmesh_schemas import DetectionPrediction  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"


class _FakeDetector:
    def __init__(self, preds: List[DetectionPrediction]) -> None:
        self.model_version = "yolo11n.pt-fake"
        self.device = "cpu"
        self.loaded = True
        self._preds = preds

    def predict(self, image: Image.Image, confidence: float) -> Tuple[List[DetectionPrediction], bytes]:
        return self._preds, render_detection_overlay(image, self._preds)


def test_detect_not_ready_returns_503():
    set_detector(None)
    client = TestClient(app)
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code == 503


def test_detect_infer_contract_and_empty_prediction(tmp_path, monkeypatch):
    from app import main as detect_main

    monkeypatch.setattr(detect_main, "settings", type("S", (), {
        "model_id": "detect",
        "task": "detection",
        "weight_path": "yolo11n.pt",
        "imgsz": 640,
        "default_confidence": 0.25,
        "device": "cpu",
        "artifact_dir": tmp_path,
    })())

    sample_pred = DetectionPrediction(
        label="bus", class_id=5, score=0.94, bbox_xyxy=(10.0, 20.0, 120.0, 240.0)
    )
    set_detector(_FakeDetector([sample_pred]))
    client = TestClient(app)

    assert client.get("/health/ready").status_code == 200
    info = client.get("/model/info").json()
    assert info["model_id"] == "detect"
    assert info["loaded"] is True

    bus_bytes = (FIXTURES / "bus.jpg").read_bytes()
    resp = client.post(
        "/infer",
        files={"file": ("bus.jpg", bus_bytes, "image/jpeg")},
        data={"request_id": "req_001"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert len(body["predictions"]) == 1
    assert body["predictions"][0]["label"] == "bus"
    assert body["artifact_id"].startswith("art_det_")

    # Empty valid prediction remains status="ok"
    set_detector(_FakeDetector([]))
    empty_resp = client.post(
        "/infer",
        files={"file": ("bus.jpg", bus_bytes, "image/jpeg")},
    )
    assert empty_resp.status_code == 200
    assert empty_resp.json()["predictions"] == []
    assert empty_resp.json()["status"] == "ok"

    # Corrupt payload rejected with 422
    bad_resp = client.post(
        "/infer",
        files={"file": ("bad.jpg", b"not-a-real-image", "image/jpeg")},
    )
    assert bad_resp.status_code == 422
    set_detector(None)
