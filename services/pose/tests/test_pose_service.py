from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Tuple

from fastapi.testclient import TestClient
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "packages" / "schemas"))
sys.path.insert(0, str(ROOT / "services" / "pose"))

from app import main as pose_main  # noqa: E402
from app.pose_estimator import COCO_KEYPOINT_NAMES, render_pose_overlay  # noqa: E402
from visionmesh_schemas import Keypoint, PosePrediction  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"


class _FakePose:
    def __init__(self, preds: List[PosePrediction]) -> None:
        self.model_version = "yolo11n-pose.pt-fake"
        self.device = "cpu"
        self.loaded = True
        self._preds = preds

    def predict(self, image: Image.Image, confidence: float) -> Tuple[List[PosePrediction], bytes]:
        return self._preds, render_pose_overlay(image, self._preds)


def test_pose_not_ready_503():
    assert len(COCO_KEYPOINT_NAMES) == 17
    pose_main.set_estimator(None)
    client = TestClient(pose_main.app)
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code == 503


def test_pose_infer_contract_and_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(pose_main, "settings", type("S", (), {
        "model_id": "pose",
        "task": "pose_estimation",
        "weight_path": "yolo11n-pose.pt",
        "imgsz": 640,
        "default_confidence": 0.25,
        "device": "cpu",
        "artifact_dir": tmp_path,
    })())

    kps = [
        Keypoint(name="nose", x=100.0, y=60.0, conf=0.98),
        Keypoint(name="left_shoulder", x=80.0, y=110.0, conf=0.94),
        Keypoint(name="right_shoulder", x=120.0, y=110.0, conf=0.95),
    ]
    pred = PosePrediction(label="person", score=0.93, bbox_xyxy=(50.0, 30.0, 160.0, 300.0), keypoints=kps)
    pose_main.set_estimator(_FakePose([pred]))
    client = TestClient(pose_main.app)

    assert client.get("/health/ready").status_code == 200
    zidane_bytes = (FIXTURES / "zidane.jpg").read_bytes()
    resp = client.post("/infer", files={"file": ("zidane.jpg", zidane_bytes, "image/jpeg")})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["artifact_id"].startswith("art_pose_")
    assert len(body["predictions"][0]["keypoints"]) == 3

    pose_main.set_estimator(_FakePose([]))
    empty = client.post("/infer", files={"file": ("zidane.jpg", zidane_bytes, "image/jpeg")})
    assert empty.status_code == 200
    assert empty.json()["predictions"] == []
    pose_main.set_estimator(None)
