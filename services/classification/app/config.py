from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ClassificationSettings:
    model_id: str = "classification"
    task: str = "classification"
    weight_path: str = os.getenv("MODEL_WEIGHT_PATH", "yolo11n-cls.pt")
    imgsz: int = int(os.getenv("MODEL_IMGSZ", "224"))
    top_k: int = int(os.getenv("TOP_K", "5"))
    device: str = os.getenv("MODEL_DEVICE", "cpu")
    artifact_dir: Path = Path(os.getenv("ARTIFACT_DIR", "./data/artifacts"))


settings = ClassificationSettings()
