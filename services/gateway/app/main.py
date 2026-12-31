from __future__ import annotations

import asyncio
import time
import uuid
from typing import Dict, List, Optional, Tuple

import httpx
from fastapi import FastAPI, File, Form, Response, UploadFile
from fastapi.responses import JSONResponse
from visionmesh_schemas import (
    AggregateResponse,
    HealthLiveResponse,
    HealthReadyResponse,
    ModelHealthEntry,
    ModelId,
    ModelRegistryEntry,
    ModelResult,
    ModelRunStatus,
    OverallStatus,
    SafeError,
    compute_overall_status,
    deduplicate_model_ids,
)

from .artifacts import LocalArtifactStore
from .config import settings
from .registry import build_default_registry
from .validation import MediaValidationError, validate_image_bytes

app = FastAPI(
    title="VisionMesh AI Gateway",
    version="0.2.0",
    description="Central gateway: health, registry, validated image inference & opaque artifacts.",
)

REGISTRY: Dict[ModelId, ModelRegistryEntry] = build_default_registry(settings)
ARTIFACTS = LocalArtifactStore(settings.artifact_dir, ttl_seconds=settings.artifact_ttl_seconds)
_INFLIGHT_SEM = asyncio.Semaphore(settings.max_inflight_requests)
_ACTIVE_INFLIGHT = 0


def _error_response(status_code: int, code: str, message: str, retryable: bool = False) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "error": SafeError(code=code, message=message, retryable=retryable).model_dump()
        },
    )


def _parse_model_list(raw_models: List[str]) -> List[ModelId]:
    flattened: List[str] = []
    for entry in raw_models:
        flattened.extend(entry.split(","))
    return deduplicate_model_ids(flattened)


@app.get("/health/live", response_model=HealthLiveResponse)
async def health_live() -> HealthLiveResponse:
    return HealthLiveResponse(service=settings.service_name)


@app.get("/health/ready", response_model=HealthReadyResponse)
async def health_ready() -> HealthReadyResponse:
    """Gateway readiness is independent of individual model availability."""
    return HealthReadyResponse(
        status="ready",
        service=settings.service_name,
        registry_loaded=len(REGISTRY) > 0,
        details={"registered_models": len(REGISTRY)},
    )


@app.get("/api/v1/models")
async def list_models() -> Dict[str, List[dict]]:
    public_entries = [
        {
            "id": entry.id.value,
            "task": entry.task,
            "weight": entry.weight,
            "imgsz": entry.imgsz,
            "enabled": entry.enabled,
        }
        for entry in REGISTRY.values()
    ]
    return {"models": public_entries}


async def _probe_model(client: httpx.AsyncClient, entry: ModelRegistryEntry) -> ModelHealthEntry:
    start = time.perf_counter()
    try:
        resp = await client.get(f"{entry.service_url.rstrip('/')}/health/ready")
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        if resp.status_code == 200:
            return ModelHealthEntry(id=entry.id, ready=True, latency_ms=elapsed_ms)
        return ModelHealthEntry(
            id=entry.id,
            ready=False,
            latency_ms=elapsed_ms,
            error=f"HTTP_{resp.status_code}",
        )
    except httpx.HTTPError:
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return ModelHealthEntry(
            id=entry.id,
            ready=False,
            latency_ms=elapsed_ms,
            error="UNAVAILABLE",
        )


@app.get("/api/v1/models/health")
async def models_health() -> Dict[str, Dict[str, dict]]:
    timeout = httpx.Timeout(settings.health_probe_timeout_seconds)
    async with httpx.AsyncClient(timeout=timeout) as client:
        probes = await asyncio.gather(
            *[_probe_model(client, entry) for entry in REGISTRY.values()]
        )
    return {
        "models": {
            p.id.value: {
                "ready": p.ready,
                "latency_ms": p.latency_ms,
                "error": p.error,
            }
            for p in probes
        }
    }


async def _dispatch_single_model(
    client: httpx.AsyncClient,
    request_id: str,
    entry: ModelRegistryEntry,
    file_bytes: bytes,
    filename: str,
    media_type: str,
    confidence: Optional[float],
) -> Tuple[str, ModelResult]:
    start = time.perf_counter()
    data = {"request_id": request_id}
    if confidence is not None:
        data["confidence"] = str(confidence)
    files = {"file": (filename, file_bytes, media_type)}
    try:
        resp = await client.post(
            f"{entry.service_url.rstrip('/')}/infer",
            data=data,
            files=files,
        )
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        if resp.status_code != 200:
            return entry.id.value, ModelResult(
                status=ModelRunStatus.ERROR,
                model_version=entry.weight,
                latency_ms=elapsed_ms,
                error=SafeError(
                    code=f"SERVICE_HTTP_{resp.status_code}",
                    message=f"Model service '{entry.id.value}' returned HTTP {resp.status_code}.",
                    retryable=resp.status_code >= 500,
                ),
            )
        payload = resp.json()
        return entry.id.value, ModelResult(
            status=ModelRunStatus.OK,
            model_version=str(payload.get("model_version", entry.weight)),
            device=str(payload.get("device", "cpu")),
            latency_ms=float(payload.get("latency_ms", elapsed_ms)),
            predictions=payload.get("predictions", []),
            artifact_id=payload.get("artifact_id"),
            error=None,
        )
    except httpx.TimeoutException:
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return entry.id.value, ModelResult(
            status=ModelRunStatus.ERROR,
            model_version=entry.weight,
            latency_ms=elapsed_ms,
            error=SafeError(
                code="SERVICE_TIMEOUT",
                message=f"Model service '{entry.id.value}' exceeded {settings.image_deadline_seconds}s deadline.",
                retryable=True,
            ),
        )
    except httpx.HTTPError:
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return entry.id.value, ModelResult(
            status=ModelRunStatus.ERROR,
            model_version=entry.weight,
            latency_ms=elapsed_ms,
            error=SafeError(
                code="SERVICE_UNAVAILABLE",
                message=f"Model service '{entry.id.value}' is currently unavailable.",
                retryable=True,
            ),
        )


@app.post("/api/v1/inference/image", response_model=AggregateResponse)
async def infer_image(
    file: UploadFile = File(...),
    models: List[str] = Form(...),
    confidence: Optional[float] = Form(default=None),
):
    global _ACTIVE_INFLIGHT

    # 1. Validate & deduplicate selected model IDs (400)
    try:
        selected_ids = _parse_model_list(models)
    except ValueError as exc:
        return _error_response(400, "INVALID_SELECTION", str(exc), retryable=False)

    if confidence is not None and not (0.0 < confidence <= 1.0):
        return _error_response(
            400,
            "INVALID_THRESHOLD",
            "Confidence threshold must be strictly between 0.0 and 1.0.",
            retryable=False,
        )

    # 2. Enforce non-blocking gateway concurrency cap (429)
    if _ACTIVE_INFLIGHT >= settings.max_inflight_requests:
        return _error_response(
            429,
            "CAPACITY_EXCEEDED",
            "Gateway concurrency limit reached. Retry shortly.",
            retryable=True,
        )

    # 3. Validate image bytes (413 / 415 / 422)
    raw = await file.read()
    try:
        validated = validate_image_bytes(
            raw,
            max_bytes=settings.max_image_bytes,
            max_pixels=settings.max_image_pixels,
        )
    except MediaValidationError as exc:
        return _error_response(exc.status_code, exc.code, exc.message, retryable=False)

    request_id = f"req_{uuid.uuid4().hex[:12]}"
    t0 = time.perf_counter()
    timeout = httpx.Timeout(settings.image_deadline_seconds)
    entries = [REGISTRY[mid] for mid in selected_ids]

    _ACTIVE_INFLIGHT += 1
    try:
        async with _INFLIGHT_SEM:
            async with httpx.AsyncClient(timeout=timeout) as client:
                pairs = await asyncio.gather(
                    *[
                        _dispatch_single_model(
                            client=client,
                            request_id=request_id,
                            entry=entry,
                            file_bytes=validated.content,
                            filename=file.filename or "upload.jpg",
                            media_type=validated.media_type,
                            confidence=confidence,
                        )
                        for entry in entries
                    ]
                )
    finally:
        _ACTIVE_INFLIGHT -= 1

    results = dict(pairs)
    overall = compute_overall_status(results)
    total_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    # If zero services ran successfully because all are unavailable -> 503
    if overall == OverallStatus.ERROR and all(
        r.error and r.error.code == "SERVICE_UNAVAILABLE" for r in results.values()
    ):
        return _error_response(
            503,
            "NO_MODELS_AVAILABLE",
            "No requested model service is currently available.",
            retryable=True,
        )

    return AggregateResponse(
        request_id=request_id,
        status=overall,
        media_type=validated.media_type,
        total_latency_ms=total_ms,
        results=results,
    )


@app.get("/api/v1/artifacts/{artifact_id}")
async def get_artifact(artifact_id: str) -> Response:
    found = ARTIFACTS.get(artifact_id)
    if found is None:
        return _error_response(
            404,
            "ARTIFACT_NOT_FOUND",
            "Artifact was not found or has expired.",
            retryable=False,
        )
    data, media_type = found
    return Response(content=data, media_type=media_type)
