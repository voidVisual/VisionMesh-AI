from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Tuple

from fastapi.testclient import TestClient
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "packages" / "schemas"))
sys.path.insert(0, str(ROOT / "services" / "segmentation"))

from app import main as seg_main  # noqa: E402
from app.segmenter import render_segmentation_overlay  # noqa: E402
from visionmesh_schemas import SegmentationPrediction  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"


class _FakeSegmenter:
    def __init__(self, preds: List[SegmentationPrediction]) -> None:
        self.model_version = "yolo11n-seg.pt-fake"
        self.device = "cpu"
        self.loaded = True
        self._preds = preds

    def predict(self, image: Image.Image, confidence: float) -> Tuple[List[SegmentationPrediction], bytes]:
        return self._preds, render_segmentation_overlay(image, self._preds)


def test_segmentation_not_ready_503():
    seg_main.set_segmenter(None)
    client = TestClient(seg_main.app)
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code == 503


def test_segmentation_infer_contract_and_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(seg_main, "settings", type("S", (), {
        "model_id": "segmentation",
        "task": "instance_segmentation",
        "weight_path": "yolo11n-seg.pt",
        "imgsz": 640,
        "default_confidence": 0.25,
        "device": "cpu",
        "artifact_dir": tmp_path,
    })())

    pred = SegmentationPrediction(
        label="bus",
        class_id=5,
        score=0.92,
        bbox_xyxy=(20.0, 20.0, 180.0, 240.0),
        mask_polygon=[(20.0, 25.0), (175.0, 22.0), (180.0, 238.0), (22.0, 236.0)],
    )
    seg_main.set_segmenter(_FakeSegmenter([pred]))
    client = TestClient(seg_main.app)

    assert client.get("/health/ready").status_code == 200
    bus_bytes = (FIXTURES / "bus.jpg").read_bytes()
    resp = client.post("/infer", files={"file": ("bus.jpg", bus_bytes, "image/jpeg")})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["artifact_id"].startswith("art_seg_")
    assert len(body["predictions"][0]["mask_polygon"]) == 4

    seg_main.set_segmenter(_FakeSegmenter([]))
    empty = client.post("/infer", files={"file": ("bus.jpg", bus_bytes, "image/jpeg")})
    assert empty.status_code == 200
    assert empty.json()["predictions"] == []
    seg_main.set_segmenter(None)
