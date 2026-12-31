# VisionMesh AI

Multi-model computer vision inference platform serving five independent YOLO services behind a central FastAPI gateway.

**Current Sprint:** Sprint 1 (`v0.1.0` — Foundation)  
**Interactive Phase 1 Architecture & API Portal:** `docs/phase-1/index.html`  
**Delivery Source of Truth:** `docs/README.md`

## Product UI Concepts

- [Minimal inference workspace concept](docs/phase-1/minimal-ui.html) — monochrome, responsive product flow with sample data and output showcase.
- [Detailed product UI states](docs/phase-1/wireframes.html) — validation, progress, comparison, partial failure, JSON, video, health and mobile states.
- [Phase 1 architecture portal](docs/phase-1/index.html) — technical design and delivery reference.

## Repository Layout

- `packages/schemas/` — Shared versioned Pydantic v2 contracts (`visionmesh_schemas`)
- `services/gateway/` — Central FastAPI gateway (health, registry, and upcoming fan-out/jobs)
- `tests/unit/` — Automated unit tests for schemas and gateway
- `docker-compose.yml` — 7-container Compose skeleton (private `visionmesh-internal` network)
- `docs/` — PRD analysis, governance, architecture, live Phase 1 HTML portal, roadmap, model & quality plans

## Run Sprint 1 Unit Tests

```bash
python -m pytest -v tests/unit
```

## Run Gateway Locally (Sprint 1 Skeleton)

```bash
# From repo root with packages/schemas and services/gateway on PYTHONPATH
uvicorn app.main:app --host 127.0.0.1 --port 8000 --app-dir services/gateway
```
