from __future__ import annotations

import asyncio
import time
from typing import Dict, List

import httpx
from fastapi import FastAPI
from visionmesh_schemas import (
    HealthLiveResponse,
    HealthReadyResponse,
    ModelHealthEntry,
    ModelId,
    ModelRegistryEntry,
)

from .config import settings
from .registry import build_default_registry

app = FastAPI(
    title="VisionMesh AI Gateway",
    version="0.1.0",
    description="Sprint 1 foundation gateway skeleton (health & model registry).",
)

REGISTRY: Dict[ModelId, ModelRegistryEntry] = build_default_registry(settings)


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
    # Do not expose internal service URLs to public callers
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
