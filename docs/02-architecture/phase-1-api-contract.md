# Phase 1 API contract & system design summary

Status: **Proposed** (derived from `VisionMesh_AI_PRD_Formatted.docx` v1.0, 2026-12-31).  
Interactive visual portal: [docs/phase-1/index.html](../phase-1/index.html)

## Public Gateway Endpoints (`localhost:8000`)

| Method | Path | Behavior | FR/NFR |
|---|---|---|---|
| GET | `/health/live` | Gateway process liveness | NFR-011 |
| GET | `/health/ready` | Gateway readiness (independent of model failures) | NFR-011 |
| GET | `/api/v1/models` | Model registry and capabilities | FR-019, FR-035 |
| GET | `/api/v1/models/health` | Per-model readiness across five services | FR-026, NFR-011 |
| POST | `/api/v1/inference/image` | Multipart upload + selected IDs → unified envelope (`200` ok/partial) | FR-001, FR-006–021, FR-028–029 |
| POST | `/api/v1/inference/video` | Bounded short MP4 upload → async job (`202 Accepted`) | FR-002, FR-023 |
| GET | `/api/v1/jobs/{id}` | Job status, processed frames and progress | FR-033 |
| GET | `/api/v1/jobs/{id}/results` | Completed or partial video outputs | FR-023, FR-028 |
| GET | `/api/v1/artifacts/{id}` | Path-contained opaque local artifact stream | FR-022, FR-023, NFR-013 |
| GET | `/metrics` | Optional Prometheus metrics | NFR-010 |

## Internal Model Service Endpoints (private `internal:8000`)

- `POST /infer` — task-specific preprocessing, bounded inference, postprocessing, artifact write
- `GET /model/info` — task, weight version/checksum, runtime, `imgsz`, device
- `GET /health/live` & `GET /health/ready` — ready only after weights load and warm-up
- `GET /metrics` — optional operational metrics

## Unified Response Envelope

Top-level keys: `request_id`, `status` (`ok` | `partial` | `error`), `media_type`, `total_latency_ms`, `results` (keyed by model ID).  
Per-model keys: `status`, `model_version`, `device`, `latency_ms`, `predictions`, `artifact_id`, `error` (`{ code, message, retryable }`).  
Valid empty prediction (`predictions: []`, `status: "ok"`) is distinct from inference failure.

## HTTP Error Contract

`200` OK / partial • `202` video accepted • `400` invalid selection • `413` size limit • `415` unsupported format • `422` corrupt/undecodable or pixel limit • `429` capacity exceeded • `500` unexpected error (no stack trace) • `503` no requested model available • `504` overall deadline.
