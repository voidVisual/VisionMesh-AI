from __future__ import annotations

import asyncio
import time
import uuid
from contextlib import asynccontextmanager
from typing import Dict, List, Optional, Tuple

import httpx
from fastapi import FastAPI, File, Form, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from visionmesh_schemas import (
    AggregateResponse,
    HealthLiveResponse,
    HealthReadyResponse,
    JobState,
    JobStatusResponse,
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
from .jobs import SQLiteJobStore
from .registry import build_default_registry
from .validation import MediaValidationError, validate_image_bytes, validate_video_bytes
from .video_runner import run_video_job

REGISTRY: Dict[ModelId, ModelRegistryEntry] = build_default_registry(settings)
ARTIFACTS = LocalArtifactStore(settings.artifact_dir, ttl_seconds=settings.artifact_ttl_seconds)
JOBS = SQLiteJobStore(settings.jobs_db_path)
_INFLIGHT_SEM = asyncio.Semaphore(settings.max_inflight_requests)
_ACTIVE_INFLIGHT = 0


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Explicit PRD restart semantics: mark interrupted QUEUED/RUNNING jobs FAILED
    JOBS.mark_interrupted_jobs_failed()
    ARTIFACTS.cleanup_expired()
    yield


app = FastAPI(
    title="VisionMesh AI Gateway",
    version="0.5.0",
    description="Central gateway: health, registry, image & async video jobs, opaque artifacts.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:3000", "http://localhost:3000"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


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


@app.post("/api/v1/inference/video", status_code=202)
async def infer_video(
    file: UploadFile = File(...),
    models: List[str] = Form(...),
    output_fps: int = Form(default=24),
    max_frames: int = Form(default=30),
):
    try:
        selected_ids = _parse_model_list(models)
    except ValueError as exc:
        return _error_response(400, "INVALID_SELECTION", str(exc), retryable=False)

    if not (1 <= output_fps <= 30) or not (5 <= max_frames <= 120):
        return _error_response(
            400,
            "INVALID_VIDEO_PARAMS",
            "output_fps must be between 1 and 30; max_frames must be between 5 and 120.",
            retryable=False,
        )

    if JOBS.has_active_job():
        return _error_response(
            429,
            "VIDEO_QUEUE_FULL",
            "Another video job is already active (limit: 1). Retry after it finishes.",
            retryable=True,
        )

    raw = await file.read()
    try:
        validate_video_bytes(raw, max_bytes=settings.max_video_bytes)
    except MediaValidationError as exc:
        return _error_response(exc.status_code, exc.code, exc.message, retryable=False)

    ARTIFACTS.save(raw, "video/mp4", prefix="art_vid_in")
    job = JOBS.create_job(
        model_ids=[m.value for m in selected_ids],
        sampled_fps=output_fps,
    )
    asyncio.create_task(
        run_video_job(
            job_id=job.job_id,
            video_bytes=raw,
            selected_ids=selected_ids,
            registry=REGISTRY,
            job_store=JOBS,
            artifact_store=ARTIFACTS,
            artifact_dir=settings.artifact_dir,
            sampled_fps=settings.video_sampled_fps,
            max_frames=max_frames,
            output_fps=output_fps,
            timeout_seconds=settings.image_deadline_seconds,
        )
    )
    return JSONResponse(
        status_code=202,
        content={
            "job_id": job.job_id,
            "status": job.status.value,
            "sampled_fps": output_fps,
            "max_frames": max_frames,
            "poll_url": f"/api/v1/jobs/{job.job_id}",
        },
    )


@app.get("/api/v1/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str):
    job = JOBS.get_job(job_id)
    if job is None:
        return _error_response(404, "JOB_NOT_FOUND", "Video job was not found.", retryable=False)
    return job


@app.get("/api/v1/jobs/{job_id}/results")
async def get_job_results(job_id: str):
    job = JOBS.get_job(job_id)
    if job is None:
        return _error_response(404, "JOB_NOT_FOUND", "Video job was not found.", retryable=False)
    if job.status in (JobState.QUEUED, JobState.RUNNING):
        return _error_response(
            409,
            "JOB_NOT_FINISHED",
            "Video job is still processing. Continue polling /api/v1/jobs/{id}.",
            retryable=True,
        )
    return JOBS.get_results(job_id)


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
