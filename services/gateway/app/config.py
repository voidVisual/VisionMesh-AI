from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class GatewaySettings:
    """Environment-driven gateway configuration (Sprint 2 proposed defaults)."""

    service_name: str = "gateway"
    host: str = os.getenv("GATEWAY_HOST", "127.0.0.1")
    port: int = int(os.getenv("GATEWAY_PORT", "8000"))

    # Proposed PRD limits (pending measurement and approval)
    max_image_bytes: int = int(os.getenv("MAX_IMAGE_BYTES", str(10 * 1024 * 1024)))
    max_image_pixels: int = int(os.getenv("MAX_IMAGE_PIXELS", str(40_000_000)))
    max_video_bytes: int = int(os.getenv("MAX_VIDEO_BYTES", str(50 * 1024 * 1024)))
    max_video_seconds: int = int(os.getenv("MAX_VIDEO_SECONDS", "15"))
    video_sampled_fps: int = int(os.getenv("VIDEO_SAMPLED_FPS", "5"))
    max_inflight_requests: int = int(os.getenv("MAX_INFLIGHT_REQUESTS", "4"))
    image_deadline_seconds: float = float(os.getenv("IMAGE_DEADLINE_SECONDS", "30.0"))
    health_probe_timeout_seconds: float = float(os.getenv("HEALTH_PROBE_TIMEOUT_SECONDS", "2.0"))
    artifact_ttl_seconds: int = int(os.getenv("ARTIFACT_TTL_SECONDS", "3600"))
    artifact_dir: Path = Path(os.getenv("ARTIFACT_DIR", "./data/artifacts"))
    jobs_db_path: Path = Path(os.getenv("JOBS_DB_PATH", "./data/jobs/jobs.sqlite3"))

    detect_url: str = os.getenv("DETECT_SERVICE_URL", "http://detect:8000")
    segmentation_url: str = os.getenv("SEGMENTATION_SERVICE_URL", "http://segmentation:8000")
    pose_url: str = os.getenv("POSE_SERVICE_URL", "http://pose:8000")
    classification_url: str = os.getenv("CLASSIFICATION_SERVICE_URL", "http://classification:8000")
    obb_url: str = os.getenv("OBB_SERVICE_URL", "http://obb:8000")


settings = GatewaySettings()
