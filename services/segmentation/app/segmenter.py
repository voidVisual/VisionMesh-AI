from __future__ import annotations

import hashlib
import io
import uuid
from pathlib import Path
from typing import Dict, List, Protocol, Tuple

from PIL import Image, ImageDraw
from visionmesh_schemas import SegmentationPrediction


class SegmenterBackend(Protocol):
    model_version: str
    device: str
    loaded: bool

    def predict(
        self,
        image: Image.Image,
        confidence: float,
    ) -> Tuple[List[SegmentationPrediction], bytes]:
        ...


class UltralyticsSegmenter:
    """Real YOLO instance-segmentation adapter (yolo11n-seg.pt)."""

    def __init__(self, weight_path: str, imgsz: int = 640, device: str = "cpu") -> None:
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
    ) -> Tuple[List[SegmentationPrediction], bytes]:
        outputs = self._model.predict(
            source=image,
            imgsz=self.imgsz,
            conf=confidence,
            device=self.device,
            verbose=False,
        )
        preds: List[SegmentationPrediction] = []
        result = outputs[0]
        names: Dict[int, str] = result.names or {}
        if result.boxes is not None:
            polys = result.masks.xy if result.masks is not None else []
            for idx, box in enumerate(result.boxes):
                cls_id = int(box.cls.item())
                score = float(box.conf.item())
                x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
                polygon: List[Tuple[float, float]] = []
                if idx < len(polys):
                    polygon = [(round(float(x), 1), round(float(y), 1)) for x, y in polys[idx]]
                preds.append(
                    SegmentationPrediction(
                        label=str(names.get(cls_id, cls_id)),
                        class_id=cls_id,
                        score=round(score, 4),
                        bbox_xyxy=(round(x1, 2), round(y1, 2), round(x2, 2), round(y2, 2)),
                        mask_polygon=polygon,
                    )
                )
        rendered = render_segmentation_overlay(image, preds)
        return preds, rendered


def render_segmentation_overlay(image: Image.Image, preds: List[SegmentationPrediction]) -> bytes:
    """Render semi-transparent instance mask polygons and boxes to JPEG."""
    base = image.convert("RGBA")
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for pred in preds:
        if len(pred.mask_polygon) >= 3:
            draw.polygon(pred.mask_polygon, fill=(0, 80, 255, 64), outline=(0, 80, 255, 220))
        x1, y1, x2, y2 = pred.bbox_xyxy
        draw.rectangle([x1, y1, x2, y2], outline=(0, 143, 57, 220), width=2)
        draw.text((x1 + 4, max(0.0, y1 - 12)), f"{pred.label} {pred.score:.2f}", fill=(0, 80, 255, 255))
    combined = Image.alpha_composite(base, overlay).convert("RGB")
    buf = io.BytesIO()
    combined.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def save_artifact_bytes(artifact_dir: Path, data: bytes) -> str:
    artifact_dir.mkdir(parents=True, exist_ok=True)
    artifact_id = f"art_seg_{uuid.uuid4().hex[:12]}"
    (artifact_dir / f"{artifact_id}.jpg").write_bytes(data)
    return artifact_id
