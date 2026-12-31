from __future__ import annotations

import hashlib
import io
import math
import uuid
from pathlib import Path
from typing import Dict, List, Protocol, Tuple

from PIL import Image, ImageDraw
from visionmesh_schemas import ObbPrediction


class ObbBackend(Protocol):
    model_version: str
    device: str
    loaded: bool

    def predict(
        self,
        image: Image.Image,
        confidence: float,
    ) -> Tuple[List[ObbPrediction], bytes]:
        ...


class UltralyticsObbDetector:
    """Real YOLO oriented-bounding-box adapter (yolo11n-obb.pt, aerial DOTA domain)."""

    def __init__(self, weight_path: str, imgsz: int = 1024, device: str = "cpu") -> None:
        from ultralytics import YOLO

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
    ) -> Tuple[List[ObbPrediction], bytes]:
        outputs = self._model.predict(
            source=image,
            imgsz=self.imgsz,
            conf=confidence,
            device=self.device,
            verbose=False,
        )
        preds: List[ObbPrediction] = []
        result = outputs[0]
        names: Dict[int, str] = result.names or {}
        if result.obb is not None:
            corners_all = result.obb.xyxyxyxy.tolist()
            xywhr_all = result.obb.xywhr.tolist()
            cls_all = result.obb.cls.tolist()
            conf_all = result.obb.conf.tolist()
            for corners, xywhr, cls_val, score in zip(corners_all, xywhr_all, cls_all, conf_all):
                c_tuple = tuple((round(float(x), 1), round(float(y), 1)) for x, y in corners[:4])
                angle_deg = round(math.degrees(float(xywhr[4])), 2)
                cls_id = int(cls_val)
                preds.append(
                    ObbPrediction(
                        label=str(names.get(cls_id, cls_id)),
                        class_id=cls_id,
                        score=round(float(score), 4),
                        corners_xy=c_tuple,  # type: ignore[arg-type]
                        angle_deg=angle_deg,
                    )
                )
        rendered = render_obb_overlay(image, preds)
        return preds, rendered


def render_obb_overlay(image: Image.Image, preds: List[ObbPrediction]) -> bytes:
    """Render rotated 4-corner bounding polygons and angle labels to JPEG."""
    canvas = image.convert("RGB").copy()
    draw = ImageDraw.Draw(canvas)
    for pred in preds:
        pts = list(pred.corners_xy)
        draw.polygon(pts, outline=(220, 0, 0), width=2)
        draw.text((pts[0][0] + 2, max(0.0, pts[0][1] - 12)), f"{pred.label} {pred.score:.2f} ({pred.angle_deg}°)", fill=(220, 0, 0))
    buf = io.BytesIO()
    canvas.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def save_artifact_bytes(artifact_dir: Path, data: bytes) -> str:
    artifact_dir.mkdir(parents=True, exist_ok=True)
    artifact_id = f"art_obb_{uuid.uuid4().hex[:12]}"
    (artifact_dir / f"{artifact_id}.jpg").write_bytes(data)
    return artifact_id
