# Architecture baseline

Status: Proposed. No implementation was found in the inspected workspace. Target baseline: local Docker Compose, pending approval.

## Logical view

Browser UI → central gateway → detection, segmentation, pose, classification and OBB services.

The gateway validates media and model IDs, dispatches bounded concurrent calls, applies deadlines and aggregates per-model outcomes. Model services own their model lifecycle and task-specific preprocessing, inference and postprocessing. Video uses bounded asynchronous jobs. Model containers remain on a private service network.

## Proposed deployment units

| Unit | Responsibility | Exposure |
|---|---|---|
| Frontend | Upload, selection, progress, comparison, JSON | Local port 3000 |
| Gateway | Validation, registry, concurrency, fan-out, jobs, artifacts | Local port 8000 |
| Five model services | Independent task pipeline and model | Private network |
| Optional metrics | Prometheus/Grafana or equivalent | Optional profile |

## PRD contracts

Gateway: GET /health/live, /health/ready, /api/v1/models, /api/v1/models/health; POST /api/v1/inference/image; POST /api/v1/inference/video returning 202; GET /api/v1/jobs/{id}, /results; GET /api/v1/artifacts/{id}; optional /metrics.

Model services: POST /infer, GET /model/info, /health/live, /health/ready, optional /metrics.

Aggregate response: request ID, status, media type, total latency, and keyed result for each selected model. Each result has status, model version, latency, predictions, artifact reference or safe structured error. Empty prediction is not failure. Do not expose filesystem paths or stack traces.

## Fault and resource policy

Dispatch selected services concurrently with deadlines and bounded in-flight work. Preserve partial success. Return stable failure if no requested service runs. Avoid automatic inference retries by default. An HTTP timeout does not prove GPU work stopped. Bound upload bytes, decoded pixels, video duration, frames, queue depth, memory and retention.

PRD's 10 MB image, 50 MB/15 second video, 5 sampled FPS, one active video job and one-hour retention are hypotheses pending measurement and approval.

## Security baseline

Bind frontend and gateway locally for demo; model endpoints stay private. Validate actual decoded content, generate opaque artifact IDs, enforce path containment, limit retention, redact logs, pin dependencies and scan images. Design authentication and threat model before non-local exposure.

## Proposed stack

Next.js/TypeScript/Tailwind/shadcn/ui/TanStack Query; Python 3.11/FastAPI/HTTPX/Pydantic; Ultralytics/PyTorch/OpenCV/Pillow/NumPy/FFmpeg (optional ONNXRuntime or OpenCV-DNN CPU inference backend via `examples/python/ONNXRuntime/` — ADR-006); SQLite and Docker volumes; Docker Compose (referencing Ultralytics `docker/Dockerfile-cpu` and GPU profiles); Pytest/Playwright/Locust/GitHub Actions/Trivy. Pin versions and verify legal and host compatibility in Sprint 1. CPU baseline; GPU override only after host smoke and VRAM checks. Note: `examples/python/High-Resolution-Tiling/` is available as a future OBB aerial enhancement.

## Decisions required before release

Deployment boundary; license and weight distribution; job persistence and restart semantics; artifact quotas and cleanup; concurrency/resource budgets; API versioning; monitoring requirement.
