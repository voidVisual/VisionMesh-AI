from __future__ import annotations

import hashlib
import io
import uuid
from pathlib import Path
from typing import List, Protocol, Tuple

from PIL import Image, ImageDraw
from visionmesh_schemas import Keypoint, PosePrediction

# Verified COCO 17 keypoint names from local Ultralytics coco8-pose.yaml
COCO_KEYPOINT_NAMES: Tuple[str, ...] = (
    "nose",
    "left_eye",
    "right_eye",
    "left_ear",
    "right_ear",
    "left_shoulder",
    "right_shoulder",
    "left_elbow",
    "right_elbow",
    "left_wrist",
    "right_wrist",
    "left_hip",
    "right_hip",
    "left_knee",
    "right_knee",
    "left_ankle",
    "right_ankle",
)

COCO_SKELETON_EDGES: Tuple[Tuple[int, int], ...] = (
    (0, 1), (0, 2), (1, 3), (2, 4),
    (5, 6), (5, 7), (7, 9), (6, 8), (8, 10),
    (5, 11), (6, 12), (11, 12),
    (11, 13), (13, 15), (12, 14), (14, 16),
)


class PoseBackend(Protocol):
    model_version: str
    device: str
    loaded: bool

    def predict(
        self,
        image: Image.Image,
        confidence: float,
    ) -> Tuple[List[PosePrediction], bytes]:
        ...


class UltralyticsPoseEstimator:
    """Real YOLO pose-estimation adapter (yolo11n-pose.pt)."""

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
    ) -> Tuple[List[PosePrediction], bytes]:
        outputs = self._model.predict(
            source=image,
            imgsz=self.imgsz,
            conf=confidence,
            device=self.device,
            verbose=False,
        )
        preds: List[PosePrediction] = []
        result = outputs[0]
        if result.boxes is not None and result.keypoints is not None:
            xy_all = result.keypoints.xy.tolist()
            conf_all = (
                result.keypoints.conf.tolist()
                if result.keypoints.conf is not None
                else None
            )
            for idx, box in enumerate(result.boxes):
                score = float(box.conf.item())
                x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
                keypoints: List[Keypoint] = []
                if idx < len(xy_all):
                    for k_idx, (kx, ky) in enumerate(xy_all[idx]):
                        k_name = (
                            COCO_KEYPOINT_NAMES[k_idx]
                            if k_idx < len(COCO_KEYPOINT_NAMES)
                            else f"kp_{k_idx}"
                        )
                        k_conf = float(conf_all[idx][k_idx]) if conf_all is not None else 1.0
                        keypoints.append(
                            Keypoint(
                                name=k_name,
                                x=round(float(kx), 1),
                                y=round(float(ky), 1),
                                conf=round(max(0.0, min(1.0, k_conf)), 3),
                            )
                        )
                preds.append(
                    PosePrediction(
                        label="person",
                        score=round(score, 4),
                        bbox_xyxy=(round(x1, 2), round(y1, 2), round(x2, 2), round(y2, 2)),
                        keypoints=keypoints,
                    )
                )
        rendered = render_pose_overlay(image, preds)
        return preds, rendered


def render_pose_overlay(image: Image.Image, preds: List[PosePrediction]) -> bytes:
    """Render resolution-scaled person boxes, thick skeleton edges, and ringed keypoints."""
    canvas = image.convert("RGB").copy()
    draw = ImageDraw.Draw(canvas)
    w, h = canvas.size
    stroke = max(3, int(min(w, h) * 0.006))
    kp_r = max(5, int(min(w, h) * 0.009))
    for pred in preds:
        x1, y1, x2, y2 = pred.bbox_xyxy
        draw.rectangle([x1, y1, x2, y2], outline=(0, 175, 85), width=stroke)
        kps = pred.keypoints
        for a, b in COCO_SKELETON_EDGES:
            if a < len(kps) and b < len(kps) and kps[a].conf >= 0.3 and kps[b].conf >= 0.3:
                draw.line([(kps[a].x, kps[a].y), (kps[b].x, kps[b].y)], fill=(0, 200, 100), width=stroke)
        for kp in kps:
            if kp.conf >= 0.3:
                draw.ellipse([kp.x - kp_r, kp.y - kp_r, kp.x + kp_r, kp.y + kp_r], fill=(0, 95, 255), outline=(255, 255, 255), width=2)
    buf = io.BytesIO()
    canvas.save(buf, format="JPEG", quality=93)
    return buf.getvalue()


def save_artifact_bytes(artifact_dir: Path, data: bytes) -> str:
    artifact_dir.mkdir(parents=True, exist_ok=True)
    artifact_id = f"art_pose_{uuid.uuid4().hex[:12]}"
    (artifact_dir / f"{artifact_id}.jpg").write_bytes(data)
    return artifact_id
