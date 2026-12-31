from __future__ import annotations

import hashlib
import io
import uuid
from pathlib import Path
from typing import Dict, List, Protocol, Tuple

from PIL import Image, ImageDraw
from visionmesh_schemas import ClassificationPrediction


class ClassifierBackend(Protocol):
    model_version: str
    device: str
    loaded: bool

    def predict(
        self,
        image: Image.Image,
        top_k: int,
    ) -> Tuple[List[ClassificationPrediction], bytes]:
        ...


class UltralyticsClassifier:
    """Real YOLO classification adapter (yolo11n-cls.pt, imgsz=224)."""

    def __init__(self, weight_path: str, imgsz: int = 224, device: str = "cpu") -> None:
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
        top_k: int,
    ) -> Tuple[List[ClassificationPrediction], bytes]:
        outputs = self._model.predict(
            source=image,
            imgsz=self.imgsz,
            device=self.device,
            verbose=False,
        )
        preds: List[ClassificationPrediction] = []
        result = outputs[0]
        names: Dict[int, str] = result.names or {}
        if result.probs is not None:
            top_indices = result.probs.top5[:top_k]
            top_confs = result.probs.top5conf.tolist()[:top_k]
            for rank, (cls_id, score) in enumerate(zip(top_indices, top_confs), start=1):
                preds.append(
                    ClassificationPrediction(
                        rank=rank,
                        label=str(names.get(int(cls_id), int(cls_id))),
                        class_id=int(cls_id),
                        score=round(float(score), 4),
                    )
                )
        rendered = render_classification_overlay(image, preds)
        return preds, rendered


def render_classification_overlay(image: Image.Image, preds: List[ClassificationPrediction]) -> bytes:
    """Render top-k class labels in a minimal dark header strip over the image."""
    canvas = image.convert("RGB").copy()
    draw = ImageDraw.Draw(canvas)
    strip_h = 18 * max(1, len(preds)) + 10
    draw.rectangle([0, 0, canvas.width, min(strip_h, canvas.height)], fill=(18, 18, 18))
    if not preds:
        draw.text((8, 6), "No class predictions", fill=(255, 255, 255))
    else:
        for i, pred in enumerate(preds):
            draw.text((8, 6 + i * 18), f"#{pred.rank} {pred.label} ({pred.score:.2f})", fill=(255, 255, 255))
    buf = io.BytesIO()
    canvas.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def save_artifact_bytes(artifact_dir: Path, data: bytes) -> str:
    artifact_dir.mkdir(parents=True, exist_ok=True)
    artifact_id = f"art_cls_{uuid.uuid4().hex[:12]}"
    (artifact_dir / f"{artifact_id}.jpg").write_bytes(data)
    return artifact_id
