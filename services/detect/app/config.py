from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DetectSettings:
    model_id: str = "detect"
    task: str = "detection"
    weight_path: str = os.getenv("MODEL_WEIGHT_PATH", "yolo11n.pt")
    imgsz: int = int(os.getenv("MODEL_IMGSZ", "640"))
    default_confidence: float = float(os.getenv("DEFAULT_CONFIDENCE", "0.25"))
    device: str = os.getenv("MODEL_DEVICE", "cpu")
    artifact_dir: Path = Path(os.getenv("ARTIFACT_DIR", "./data/artifacts"))


settings = DetectSettings()
