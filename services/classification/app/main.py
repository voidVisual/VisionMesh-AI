from __future__ import annotations

import io
import time
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import JSONResponse
from PIL import Image, UnidentifiedImageError
from visionmesh_schemas import HealthLiveResponse, HealthReadyResponse

from .classifier import ClassifierBackend, UltralyticsClassifier, save_artifact_bytes
from .config import settings

_CLASSIFIER: Optional[ClassifierBackend] = None


def set_classifier(backend: Optional[ClassifierBackend]) -> None:
    global _CLASSIFIER
    _CLASSIFIER = backend


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global _CLASSIFIER
    if _CLASSIFIER is None:
        try:
            _CLASSIFIER = UltralyticsClassifier(
                weight_path=settings.weight_path,
                imgsz=settings.imgsz,
                device=settings.device,
            )
        except Exception:
            _CLASSIFIER = None
    yield


app = FastAPI(
    title="VisionMesh AI — Classification Service",
    version="0.4.0",
    description="Independent image-classification microservice (yolo11n-cls.pt).",
    lifespan=lifespan,
)


@app.get("/health/live", response_model=HealthLiveResponse)
async def health_live() -> HealthLiveResponse:
    return HealthLiveResponse(service=settings.model_id)


@app.get("/health/ready", response_model=HealthReadyResponse)
async def health_ready():
    ready = _CLASSIFIER is not None and _CLASSIFIER.loaded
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
        "device": _CLASSIFIER.device if _CLASSIFIER else settings.device,
        "loaded": bool(_CLASSIFIER and _CLASSIFIER.loaded),
    }


@app.post("/infer")
async def infer(
    file: UploadFile = File(...),
    request_id: str = Form(default=""),
):
    if _CLASSIFIER is None or not _CLASSIFIER.loaded:
        return JSONResponse(
            status_code=503,
            content={"error": {"code": "MODEL_NOT_READY", "message": "Classification model is not loaded."}},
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

    t0 = time.perf_counter()
    preds, annotated_bytes = _CLASSIFIER.predict(rgb, top_k=settings.top_k)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    artifact_id = save_artifact_bytes(settings.artifact_dir, annotated_bytes)

    return {
        "request_id": request_id,
        "status": "ok",
        "model_version": _CLASSIFIER.model_version,
        "device": _CLASSIFIER.device,
        "latency_ms": latency_ms,
        "predictions": [p.model_dump() for p in preds],
        "artifact_id": artifact_id,
    }
