# VisionMesh AI

Multi-model computer vision inference platform serving **five independent YOLO services** (`detect`, `segmentation`, `pose`, `classification`, `obb`) behind a central FastAPI gateway and a minimal monochrome web UI.

- **Current Release:** **`v1.0.0`** (all 8 agile mini-sprints delivered: `v0.1.0` → `v1.0.0`)
- **Automated Tests:** **67/67 passed** across 6 isolated suites
- **GitHub Repository:** `https://github.com/voidVisual/VisionMesh-AI`

## Documentation & Interactive Portals

- [Phase 1 architecture, flows, use cases & API portal](docs/phase-1/index.html)
- [Minimal inference workspace concept](docs/phase-1/minimal-ui.html)
- [Detailed 10-screen UI wireframes & error states](docs/phase-1/wireframes.html)
- [Delivery source of truth](docs/README.md) · [Traceability audit](docs/05-quality/traceability-audit.md) · [Failure analysis](docs/05-quality/failure-analysis.md) · [Dataset manifests](docs/04-models/dataset-manifests.md)

## Repository Layout

- `packages/schemas/` — Shared versioned Pydantic v2 contracts (`visionmesh_schemas`)
- `services/gateway/` — Central FastAPI gateway (`validation.py`, `artifacts.py`, `jobs.py`, `registry.py`, `main.py`)
- `services/frontend/` — Live API-connected monochrome workspace UI (`index.html`, `styles.css`, `app.js`)
- `services/{detect,segmentation,pose,classification,obb}/` — Five independent task microservices + Dockerfiles + tests
- `scripts/` — `evaluate_models.py` (reproducible eval harness) & `benchmark.py` (`p50`/`p95`/`p99` concurrent runner)
- `tests/` — Unit, validation, artifact, job, resilience tests + smoke fixtures (`bus.jpg`, `zidane.jpg`)
- `docker-compose.yml` — Hardened 7-container Compose topology (`internal: true`, loopback binds, healthchecks, resource limits)

## One-Command Showcase Launch (Pull Prebuilt Images from Docker Hub)

Anyone can pull all 7 self-contained images (including **YOLO26s weights baked in** — zero manual setup!) and run VisionMesh AI locally:

```bash
curl -O https://raw.githubusercontent.com/voidVisual/VisionMesh-AI/main/docker-compose.hub.yml
docker compose -f docker-compose.hub.yml up -d
```

- Frontend UI: `http://127.0.0.1:3000`
- Gateway API: `http://127.0.0.1:8000` (docs: `/docs`)
- Docker Hub: `voidvisual/visionmesh-{frontend,gateway,detect,segmentation,pose,classification,obb}:v1.2.0` (also `:latest`)

## One-Command Local Source Build (Developers)

```bash
cp .env.example .env
docker compose up --build -d
```

## Run Automated Tests (Local)

```bash
python -m pytest -q tests/unit
python -m pytest -q services/detect/tests
python -m pytest -q services/segmentation/tests
python -m pytest -q services/pose/tests
python -m pytest -q services/classification/tests
python -m pytest -q services/obb/tests
```

## Evaluation & Benchmarking

```bash
# Requires ultralytics + approved datasets (see docs/04-models/dataset-manifests.md)
python scripts/evaluate_models.py --task detect --data coco128.yaml --device cpu

# Run against a live gateway
python scripts/benchmark.py --url http://127.0.0.1:8000 --concurrency 5 --requests 20
```

## Release History

`v0.1.0` (S1 Foundation) · `v0.2.0` (S2 Detection) · `v0.3.0` (S3 Seg + Pose) · `v0.4.0` (S4 Cls + OBB) · `v0.5.0` (S5 Video Jobs + Live UI) · `v0.6.0` (S6 Hardened Compose + Resilience) · `v0.7.0` (S7 Eval/Bench Harnesses + Failure Analysis) · **`v1.0.0`** (S8 Regression, Traceability & Handoff)
