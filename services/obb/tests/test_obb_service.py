from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Tuple

from fastapi.testclient import TestClient
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "packages" / "schemas"))
sys.path.insert(0, str(ROOT / "services" / "obb"))

from app import main as obb_main  # noqa: E402
from app.obb_detector import render_obb_overlay  # noqa: E402
from visionmesh_schemas import ObbPrediction  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"


class _FakeObb:
    def __init__(self, preds: List[ObbPrediction]) -> None:
        self.model_version = "yolo11n-obb.pt-fake"
        self.device = "cpu"
        self.loaded = True
        self._preds = preds

    def predict(self, image: Image.Image, confidence: float) -> Tuple[List[ObbPrediction], bytes]:
        return self._preds, render_obb_overlay(image, self._preds)


def test_obb_not_ready_503():
    obb_main.set_obb(None)
    client = TestClient(obb_main.app)
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code == 503


def test_obb_infer_contract_and_empty_non_aerial(tmp_path, monkeypatch):
    monkeypatch.setattr(obb_main, "settings", type("S", (), {
        "model_id": "obb",
        "task": "oriented_detection",
        "weight_path": "yolo11n-obb.pt",
        "imgsz": 1024,
        "default_confidence": 0.25,
        "device": "cpu",
        "artifact_dir": tmp_path,
    })())

    pred = ObbPrediction(
        label="plane",
        class_id=0,
        score=0.86,
        corners_xy=((50.0, 40.0), (140.0, 20.0), (155.0, 90.0), (65.0, 110.0)),
        angle_deg=-12.5,
    )
    obb_main.set_obb(_FakeObb([pred]))
    client = TestClient(obb_main.app)

    assert client.get("/health/ready").status_code == 200
    bus_bytes = (FIXTURES / "bus.jpg").read_bytes()
    resp = client.post("/infer", files={"file": ("bus.jpg", bus_bytes, "image/jpeg")})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["artifact_id"].startswith("art_obb_")
    assert body["predictions"][0]["angle_deg"] == -12.5

    # Aerial OBB on ordinary photo often returns [] — must remain status="ok"
    obb_main.set_obb(_FakeObb([]))
    empty = client.post("/infer", files={"file": ("bus.jpg", bus_bytes, "image/jpeg")})
    assert empty.status_code == 200
    assert empty.json()["status"] == "ok"
    assert empty.json()["predictions"] == []
    obb_main.set_obb(None)
