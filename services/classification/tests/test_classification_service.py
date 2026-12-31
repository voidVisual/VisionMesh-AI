from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Tuple

from fastapi.testclient import TestClient
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "packages" / "schemas"))
sys.path.insert(0, str(ROOT / "services" / "classification"))

from app import main as cls_main  # noqa: E402
from app.classifier import render_classification_overlay  # noqa: E402
from visionmesh_schemas import ClassificationPrediction  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"


class _FakeClassifier:
    def __init__(self, preds: List[ClassificationPrediction]) -> None:
        self.model_version = "yolo11n-cls.pt-fake"
        self.device = "cpu"
        self.loaded = True
        self._preds = preds

    def predict(self, image: Image.Image, top_k: int) -> Tuple[List[ClassificationPrediction], bytes]:
        trimmed = self._preds[:top_k]
        return trimmed, render_classification_overlay(image, trimmed)


def test_classification_not_ready_503():
    cls_main.set_classifier(None)
    client = TestClient(cls_main.app)
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code == 503


def test_classification_infer_contract(tmp_path, monkeypatch):
    monkeypatch.setattr(cls_main, "settings", type("S", (), {
        "model_id": "classification",
        "task": "classification",
        "weight_path": "yolo11n-cls.pt",
        "imgsz": 224,
        "top_k": 5,
        "device": "cpu",
        "artifact_dir": tmp_path,
    })())

    preds = [
        ClassificationPrediction(rank=1, label="minibus", class_id=654, score=0.81),
        ClassificationPrediction(rank=2, label="passenger_car", class_id=705, score=0.11),
    ]
    cls_main.set_classifier(_FakeClassifier(preds))
    client = TestClient(cls_main.app)

    assert client.get("/health/ready").status_code == 200
    bus_bytes = (FIXTURES / "bus.jpg").read_bytes()
    resp = client.post("/infer", files={"file": ("bus.jpg", bus_bytes, "image/jpeg")})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["artifact_id"].startswith("art_cls_")
    assert body["predictions"][0]["rank"] == 1
    assert body["predictions"][0]["label"] == "minibus"
    cls_main.set_classifier(None)
