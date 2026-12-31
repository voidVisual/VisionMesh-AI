from __future__ import annotations

import io
import time
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import JSONResponse
from PIL import Image, UnidentifiedImageError
from visionmesh_schemas import HealthLiveResponse, HealthReadyResponse

from .config import settings
from .segmenter import SegmenterBackend, UltralyticsSegmenter, save_artifact_bytes

_SEGMENTER: Optional[SegmenterBackend] = None


def set_segmenter(backend: Optional[SegmenterBackend]) -> None:
    """Allow dependency injection for contract/unit testing."""
    global _SEGMENTER
    _SEGMENTER = backend


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global _SEGMENTER
    if _SEGMENTER is None:
        try:
            _SEGMENTER = UltralyticsSegmenter(
                weight_path=settings.weight_path,
                imgsz=settings.imgsz,
                device=settings.device,
            )
        except Exception:
            _SEGMENTER = None
    yield


app = FastAPI(
    title="VisionMesh AI — Segmentation Service",
    version="0.3.0",
    description="Independent instance-segmentation microservice (yolo11n-seg.pt).",
    lifespan=lifespan,
)


@app.get("/health/live", response_model=HealthLiveResponse)
async def health_live() -> HealthLiveResponse:
    return HealthLiveResponse(service=settings.model_id)


@app.get("/health/ready", response_model=HealthReadyResponse)
async def health_ready():
    ready = _SEGMENTER is not None and _SEGMENTER.loaded
    body = HealthReadyResponse(
        status="ready" if ready else "not_ready",
        service=settings.model_id,
        registry_loaded=ready,
        details={"model_loaded": ready, "weight": settings.weight_path},
    )
    return JSONResponse(status_code=200 if ready else 503, content=body.model_dump())


@app.get("/model/info")
async def model_info():
    return {
        "model_id": settings.model_id,
        "task": settings.task,
        "weight": settings.weight_path,
        "imgsz": settings.imgsz,
        "device": _SEGMENTER.device if _SEGMENTER else settings.device,
        "loaded": bool(_SEGMENTER and _SEGMENTER.loaded),
    }


@app.post("/infer")
async def infer(
    file: UploadFile = File(...),
    request_id: str = Form(default=""),
    confidence: Optional[float] = Form(default=None),
):
    if _SEGMENTER is None or not _SEGMENTER.loaded:
        return JSONResponse(
            status_code=503,
            content={"error": {"code": "MODEL_NOT_READY", "message": "Segmentation model is not loaded."}},
        )

    raw = await file.read()
    if not raw:
        return JSONResponse(
            status_code=422,
            content={"error": {"code": "CORRUPT_MEDIA", "message": "Empty image payload."}},
        )
    try:
        with Image.open(io.BytesIO(raw)) as img:
            img.load()
            rgb = img.convert("RGB")
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        return JSONResponse(
            status_code=422,
            content={"error": {"code": "CORRUPT_MEDIA", "message": "Image could not be decoded."}},
        )

    conf = settings.default_confidence if confidence is None else float(confidence)
    t0 = time.perf_counter()
    preds, annotated_bytes = _SEGMENTER.predict(rgb, confidence=conf)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    artifact_id = save_artifact_bytes(settings.artifact_dir, annotated_bytes)

    return {
        "request_id": request_id,
        "status": "ok",
        "model_version": _SEGMENTER.model_version,
        "device": _SEGMENTER.device,
        "latency_ms": latency_ms,
        "predictions": [p.model_dump() for p in preds],
        "artifact_id": artifact_id,
    }
