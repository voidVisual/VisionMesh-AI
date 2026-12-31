from __future__ import annotations

import hashlib
import io
import time
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Protocol, Tuple

from PIL import Image, ImageDraw
from visionmesh_schemas import DetectionPrediction


class DetectorBackend(Protocol):
    model_version: str
    device: str
    loaded: bool

    def predict(
        self,
        image: Image.Image,
        confidence: float,
    ) -> Tuple[List[DetectionPrediction], bytes]:
        ...


class UltralyticsDetector:
    """Real YOLO detection adapter (requires ultralytics + pinned weights)."""

    def __init__(self, weight_path: str, imgsz: int = 640, device: str = "cpu") -> None:
        from ultralytics import YOLO  # Local import so unit tests run without heavy ML runtime

        self._weight_path = Path(weight_path)
        self.model_version = self._weight_path.name
        self.imgsz = imgsz
        self.device = device
        self._model = YOLO(str(weight_path))
        self.checksum_sha256 = self._compute_checksum()
        self.loaded = True

    def _compute_checksum(self) -> str:
        if not self._weight_path.exists():
            return "unverified-remote"
        digest = hashlib.sha256()
        with self._weight_path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def predict(
        self,
        image: Image.Image,
        confidence: float,
    ) -> Tuple[List[DetectionPrediction], bytes]:
        outputs = self._model.predict(
            source=image,
            imgsz=self.imgsz,
            conf=confidence,
            device=self.device,
            verbose=False,
        )
        preds: List[DetectionPrediction] = []
        result = outputs[0]
        names: Dict[int, str] = result.names or {}
        if result.boxes is not None:
            for box in result.boxes:
                cls_id = int(box.cls.item())
                score = float(box.conf.item())
                x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
                preds.append(
                    DetectionPrediction(
                        label=str(names.get(cls_id, cls_id)),
                        class_id=cls_id,
                        score=round(score, 4),
                        bbox_xyxy=(round(x1, 2), round(y1, 2), round(x2, 2), round(y2, 2)),
                    )
                )
        rendered = render_detection_overlay(image, preds)
        return preds, rendered


def render_detection_overlay(image: Image.Image, preds: List[DetectionPrediction]) -> bytes:
    """Render high-contrast resolution-scaled bounding boxes and label pills."""
    canvas = image.convert("RGB").copy()
    draw = ImageDraw.Draw(canvas)
    w, h = canvas.size
    stroke = max(3, int(min(w, h) * 0.006))
    font_size = max(14, int(min(w, h) * 0.028))
    try:
        from PIL import ImageFont
        font = ImageFont.load_default(size=font_size)
    except Exception:
        font = None

    for pred in preds:
        x1, y1, x2, y2 = pred.bbox_xyxy
        draw.rectangle([x1, y1, x2, y2], outline=(0, 95, 255), width=stroke)
        label = f"{pred.label} {pred.score:.2f}"
        if font is not None:
            tb = draw.textbbox((x1, y1), label, font=font)
            tw, th = tb[2] - tb[0], tb[3] - tb[1]
        else:
            tw, th = len(label) * 7, 14
        top = max(0.0, y1 - th - 10)
        draw.rectangle([x1, top, x1 + tw + 12, top + th + 8], fill=(0, 95, 255))
        draw.text((x1 + 6, top + 3), label, fill=(255, 255, 255), font=font)
    buf = io.BytesIO()
    canvas.save(buf, format="JPEG", quality=93)
    return buf.getvalue()


def save_artifact_bytes(artifact_dir: Path, data: bytes) -> str:
    artifact_dir.mkdir(parents=True, exist_ok=True)
    artifact_id = f"art_det_{uuid.uuid4().hex[:12]}"
    (artifact_dir / f"{artifact_id}.jpg").write_bytes(data)
    return artifact_id
