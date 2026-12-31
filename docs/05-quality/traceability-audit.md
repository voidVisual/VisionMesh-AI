# Requirement traceability & release audit (`v1.0.0`)

As of: 2026-12-31  
Automated test evidence: **67/67 passed** across 6 isolated pytest suites (`tests/unit`: 57, `detect`: 2, `segmentation`: 2, `pose`: 2, `classification`: 2, `obb`: 2).

## Functional requirements traceability

| IDs | Capability | Implementation | Verification Evidence | State |
|---|---|---|---|---|
| FR-001, 003, 004 | Image upload, format (`415`), corrupt/pixel-cap (`422`), size (`413`) | `services/gateway/app/validation.py` | `tests/unit/test_validation.py` (11 passed incl. real `bus.jpg` / `zidane.jpg`) | Done |
| FR-002 | Short MP4 upload & validation (`202`, `413`, `415`, `422`) | `services/gateway/app/validation.py`, `jobs.py`, `main.py` | `tests/unit/test_jobs.py` (3 passed) | Done (contract) |
| FR-006–009 | Single/multi selection, deduplication, trigger | `packages/schemas/visionmesh_schemas/models.py`, `services/frontend/` | `tests/unit/test_schemas.py`, `test_gateway_inference.py` | Done |
| FR-010–014 | Five task services (`detect`, `seg`, `pose`, `cls`, `obb`) | `services/{detect,segmentation,pose,classification,obb}/` | 5 isolated service suites (2 passed each = 10) | Done (contract) |
| FR-015–017 | Independent preprocessing, inference, postprocessing | Per-service adapter classes (`Ultralytics*`) | Per-service contract suites + SHA-256 checksum code | Done (code) |
| FR-018–021 | Central gateway, registry, parallel fan-out, unified envelope | `services/gateway/app/{main,registry}.py` | `test_gateway.py`, `test_gateway_inference.py` | Done |
| FR-022, 024–027 | Annotated overlays, comparison UI, timing, health, raw JSON | `services/frontend/`, `docs/phase-1/` | `minimal-ui.html`, `wireframes.html`, live API-wired `services/frontend/` | Done |
| FR-028–029 | Partial success preservation & bounded timeout attribution | `services/gateway/app/main.py` | `test_resilience.py` (timeout + 500 + down preserves 2/5) | Done |
| FR-032–034 | Artifact retrieval/cleanup, video progress, restart recovery | `artifacts.py`, `jobs.py`, `main.py` | `test_artifacts.py`, `test_jobs.py`, `test_resilience.py` | Done |

## Non-functional highlights

- **Security (`NFR-013`):** Loopback-only host binds (`127.0.0.1`), `internal: true` worker network, magic-byte validation, pixel-bomb cap, opaque UUID artifact IDs with path-containment checks, zero traceback leakage (`test_resilience.py`).
- **Observability & Health (`NFR-010`, `NFR-011`):** Separated gateway `/health/live` & `/health/ready` vs `/api/v1/models/health`; Docker `healthcheck` directives on all services.
- **Reproducibility (`NFR-008`, `NFR-015`, `NFR-016`):** Pinned `requirements.txt`, `scripts/evaluate_models.py`, `scripts/benchmark.py`, `docs/04-models/dataset-manifests.md`, `docs/05-quality/failure-analysis.md`, sprint reports `S1.md`–`S8.md`, tags `v0.1.0`–`v1.0.0`.

## Honest open runtime prerequisites (not yet executed locally)

1. Install **Docker Desktop** to execute `docker compose up --build -d` and validate live container networking.
2. Install **`ultralytics`** (or `onnxruntime` per `ADR-006`) + download/pin weights (`yolo11n*.pt`) and run `scripts/evaluate_models.py` on approved datasets (`BL-04`).
3. Run `scripts/benchmark.py` against the live stack to populate actual `BM-001`–`BM-014` latency/throughput reports.
4. Resolve open product/legal decisions `BL-01`, `BL-03` (`AGPL-3.0`), `BL-06`, `BL-08`, `BL-09` before any public/commercial release.
