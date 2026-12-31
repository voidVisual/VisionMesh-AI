from __future__ import annotations

from typing import Dict

from visionmesh_schemas import ModelId, ModelRegistryEntry

from .config import GatewaySettings


def build_default_registry(cfg: GatewaySettings) -> Dict[ModelId, ModelRegistryEntry]:
    """Build the static Sprint 1 model service registry."""
    return {
        ModelId.DETECT: ModelRegistryEntry(
            id=ModelId.DETECT,
            task="detection",
            weight="yolo26s.pt",
            imgsz=640,
            service_url=cfg.detect_url,
        ),
        ModelId.SEGMENTATION: ModelRegistryEntry(
            id=ModelId.SEGMENTATION,
            task="instance_segmentation",
            weight="yolo26s-seg.pt",
            imgsz=640,
            service_url=cfg.segmentation_url,
        ),
        ModelId.POSE: ModelRegistryEntry(
            id=ModelId.POSE,
            task="pose_estimation",
            weight="yolo26s-pose.pt",
            imgsz=640,
            service_url=cfg.pose_url,
        ),
        ModelId.CLASSIFICATION: ModelRegistryEntry(
            id=ModelId.CLASSIFICATION,
            task="classification",
            weight="yolo26s-cls.pt",
            imgsz=224,
            service_url=cfg.classification_url,
        ),
        ModelId.OBB: ModelRegistryEntry(
            id=ModelId.OBB,
            task="oriented_detection",
            weight="yolo26s-obb.pt",
            imgsz=1024,
            service_url=cfg.obb_url,
        ),
    }
