<div align="center">

# VisionMesh AI

**Single-entry multi-model computer vision inference platform serving five independent YOLO26s microservices behind a central FastAPI gateway and a minimal monochrome web UI.**

[![Release](https://img.shields.io/badge/release-v1.2.0-000000?style=flat-square)](https://github.com/voidVisual/VisionMesh-AI/releases)
[![Models](https://img.shields.io/badge/models-5%20YOLO26s%20services-0050ff?style=flat-square)](docs/04-models/evaluation-report.md)
[![Tests](https://img.shields.io/badge/tests-68%20passing-008f39?style=flat-square)](docs/05-quality/traceability-audit.md)
[![Docker Hub](https://img.shields.io/badge/Docker%20Hub-voidvisual-2496ED?style=flat-square&logo=docker&logoColor=white)](https://hub.docker.com/u/voidvisual)
[![License](https://img.shields.io/badge/license-AGPL--3.0-dc0000?style=flat-square)](docs/00-governance/decisions-and-blockers.md)

**[▶ Watch Demo Video](https://drive.google.com/file/d/190tjeZiN4bnAhupGxrwSKItsRJgXSueK/view?usp=sharing)** · **[Local Setup Guide](#quick-start--local-desktop-setup-guide)** · **[Sample Test Media](#sample-testing-images--videos)** · **[Evaluation Report](docs/04-models/evaluation-report.md)**

</div>

---

## Demo Video

Click the application preview below to watch the full **VisionMesh AI** walkthrough on Google Drive:

[![Watch VisionMesh AI Demo Video](docs/phase-1/minimal-ui-preview.png)](https://drive.google.com/file/d/190tjeZiN4bnAhupGxrwSKItsRJgXSueK/view?usp=sharing)

> [Direct Link: Watch VisionMesh AI Demo on Google Drive →](https://drive.google.com/file/d/190tjeZiN4bnAhupGxrwSKItsRJgXSueK/view?usp=sharing)

---

## What VisionMesh AI Does

Real-world vision workloads require different model capabilities. **VisionMesh AI** eliminates managing separate endpoints while keeping every model container independent, versioned, and fault-isolated:

- **5 Independent Model Microservices:** Object Detection (`yolo26s.pt`), Instance Segmentation (`yolo26s-seg.pt`), Pose Estimation (`yolo26s-pose.pt`, 17 COCO keypoints), Image Classification (`yolo26s-cls.pt`, Top-5), and Oriented Detection / OBB (`yolo26s-obb.pt`, aerial rotated boxes).
- **Parallel Fan-Out & Partial Failure Isolation:** One gateway request dispatches selected models concurrently. If one service times out or crashes, surviving outputs are preserved (`HTTP 200`, `status: "partial"`).
- **Image & Playable H.264 MP4 Video Jobs:** Validated uploads (`413`/`415`/`422`), async SQLite video jobs (`HTTP 202`), user-configurable **Output FPS (`1–30`)** and **Sampled Frames (`5–120`)**, live ETA, and `ffmpeg` H.264 browser-playable outputs.
- **Security & Resource Guardrails:** Magic-byte MIME checks, decoded pixel-bomb limits, private `internal: true` worker network, opaque UUID artifacts with path-containment + TTL cleanup, concurrency caps (`429`), and restart recovery.

---

## System Architecture

```mermaid
flowchart LR
    U["Browser / Client"] --> P["Frontend UI / Nginx<br/>:80 / :3000"]
    P --> G["FastAPI Gateway<br/>:8000<br/>Validate • Registry • Fan-Out • Jobs"]

    subgraph NET["Private Docker Network (visionmesh-internal • no host ports)"]
        M1["Detection<br/>yolo26s.pt"]
        M2["Segmentation<br/>yolo26s-seg.pt"]
        M3["Pose<br/>yolo26s-pose.pt"]
        M4["Classification<br/>yolo26s-cls.pt"]
        M5["OBB (Aerial)<br/>yolo26s-obb.pt"]
    end

    G --> M1 & M2 & M3 & M4 & M5
    G --> DB[("SQLite Jobs<br/>Restart-Safe")]
    M1 & M2 & M3 & M4 & M5 --> V[("Shared Artifact Volume<br/>Opaque IDs • 1h TTL")]
    G --> V
```

---

## Quick Start — Local Desktop Setup Guide

**Prerequisites (Windows / macOS / Linux):**
- **Docker Desktop** installed and running (with Compose v2 enabled)
- **Memory:** ~8 GB free RAM recommended for all 7 containers (`~1.64 GiB` baseline on `YOLO11n`, higher under load on `YOLO26s`)
- **Disk:** ~15 GB free space for container images and temporary artifacts

### Option A: One-Command Desktop Launch via Docker Hub (Recommended — Zero Code Setup)
Pull all **7 self-contained images** from Docker Hub (**YOLO26s weights already baked in** — no manual downloads or Python setup required):

```bash
# 1. Create a folder and download the Hub compose file
mkdir visionmesh-ai && cd visionmesh-ai
curl -O https://raw.githubusercontent.com/voidVisual/VisionMesh-AI/main/docker-compose.hub.yml

# 2. Pull images and start all 7 containers
docker compose -f docker-compose.hub.yml up -d

# 3. Verify all 5 model services report ready: true (allow ~15-30s on first start)
curl http://127.0.0.1:8000/api/v1/models/health
```

Open in your browser:
- **Frontend UI:** `http://127.0.0.1:3000`
- **API Docs (Swagger):** `http://127.0.0.1:8000/docs`
- **Models Health:** `http://127.0.0.1:8000/api/v1/models/health`

Stop and clean up containers:
```bash
docker compose -f docker-compose.hub.yml down
```

---

### Option B: Local Developer Setup (Build from Source)

**Additional prerequisite:** Git (and Python 3.9+ if running local unit tests or benchmark scripts).

```bash
# 1. Clone the repository
git clone https://github.com/voidVisual/VisionMesh-AI.git
cd VisionMesh-AI

# 2. Configure environment variables
cp .env.example .env

# 3. Download YOLO26s weights into ./models (mounted read-only offline)
mkdir -p models
curl -L -o models/yolo26s.pt https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26s.pt
curl -L -o models/yolo26s-seg.pt https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26s-seg.pt
curl -L -o models/yolo26s-pose.pt https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26s-pose.pt
curl -L -o models/yolo26s-cls.pt https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26s-cls.pt
curl -L -o models/yolo26s-obb.pt https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26s-obb.pt

# 4. Build and launch all 7 containers
docker compose up --build -d

# 5. Check container status and confirm all 5 models are ready
docker compose ps
curl http://127.0.0.1:8000/api/v1/models/health
```

> **Windows PowerShell tip:** Replace `cp` with `Copy-Item .env.example .env` and use `curl.exe` instead of `curl` (PowerShell aliases `curl` to `Invoke-WebRequest`).

---

### Option C: Deploy on AWS EC2 with Terraform (`infra/`)

Provisions a single **`t3.large`** (`2 vCPU`, `8 GiB RAM`, `40 GB gp3`) Ubuntu 24.04 EC2 instance in the default VPC with a same-origin Nginx reverse proxy and saves the SSH `.pem` key locally:

```bash
terraform -chdir="infra" init
terraform -chdir="infra" apply
```

Tear down anytime: `terraform -chdir="infra" destroy`

---

## Sample Testing Images & Videos

Use these sample fixtures to test image and video inference immediately after starting the app at `http://127.0.0.1:3000`:

### Sample Images (Included in Repository)
| File Path | Size | Recommended Tasks |
|---|---:|---|
| `tests/fixtures/bus.jpg` | `134 KB` | Detection, Segmentation, Pose, Classification *(street scene; OBB validly returns 0 aerial objects)* |
| `tests/fixtures/zidane.jpg` | `49 KB` | Detection, Segmentation, Pose, Classification *(2 persons + tie)* |

### Sample Videos (Download for Local Video Mode Testing)
*(Raw MP4 files are not committed to Git to keep the repository lightweight. Download them into `tests/fixtures/videos/` for local testing:)*

| Local Path | Size | Resolution / FPS / Duration | Source |
|---|---:|---|---|
| `tests/fixtures/videos/people-detection.mp4` | `5.23 MB` | `768×432` · `12 FPS` · `49.7 s` | `intel-iot-devkit/sample-videos` |
| `tests/fixtures/videos/person-bicycle-car-detection.mp4` | `5.75 MB` | `768×432` · `12 FPS` · `53.9 s` | `intel-iot-devkit/sample-videos` |

```bash
mkdir -p tests/fixtures/videos
curl -L -o tests/fixtures/videos/people-detection.mp4 \
  https://raw.githubusercontent.com/intel-iot-devkit/sample-videos/master/people-detection.mp4
curl -L -o tests/fixtures/videos/person-bicycle-car-detection.mp4 \
  https://raw.githubusercontent.com/intel-iot-devkit/sample-videos/master/person-bicycle-car-detection.mp4
```

**How to test in the UI (`http://127.0.0.1:3000`):**
1. **Image tab:** Drag & drop `tests/fixtures/bus.jpg` (or `zidane.jpg`), select 1–5 models, and click **Run inference →**.
2. **Video (MP4) tab:** Drag & drop either downloaded `.mp4` from `tests/fixtures/videos/`, adjust **Output FPS (`1–30`)** and **Sampled frames (`5–120`)**, check the live ETA, and click **Run inference →**.
3. **Aerial OBB tip:** To see rotated OBB boxes, upload a top-down drone/satellite image (e.g., from `dota128` in `docs/04-models/dataset-manifests.md`).

---

## Measured Model Evaluation & Benchmarks

Full details, SHA-256 checksums, and **16 vector SVG confusion matrices**: [docs/04-models/evaluation-report.md](docs/04-models/evaluation-report.md)

| Task | Dataset (`imgsz`) | `YOLO11n` mAP@50–95 | **`YOLO26s` mAP@50–95** | **`YOLO26s` mAP@50** | Gain |
|---|---|---:|---:|---:|---|
| Detection (Box) | `coco128.yaml` (`640`) | `0.5059` | **`0.5771`** | **`0.7544`** | `+14.7% P` · `+7.1% mAP` |
| Segmentation (Mask) | `coco128-seg.yaml` (`640`) | `0.4136` | **`0.4924`** | **`0.7113`** | `+7.9% mAP` |
| Pose (Keypoint OKS) | `coco8-pose.yaml` (`640`) | `0.3502` | **`0.4834`** | **`0.7577`** | `+13.3% OKS` |
| OBB (Rotated Box) | `dota128.yaml` (`1024`) | `0.6554` | **`0.7317`** | **`0.9708`** | `+7.6% mAP` · FPs halved |
| Classification | `yolo26s-cls.pt` (`224`) | `N/A` | `N/A` | `N/A` | *Pending ImageNet subset (`BL-04`)* |

- **Parallel vs Sequential (`YOLO11n`, 5 models, CPU):** `782.99 ms` sequential → **`272.78 ms` parallel** (**`2.87×` speedup**).
- **Live 5-Model Parallel (`YOLO26s`, CPU):** **`706.10 ms` p50** (`0%` errors across 10 requests).
- **Total Live RAM (all 7 containers):** **`~1.64 GiB`** (`YOLO11n`).

---

## Testing, Evaluation & Benchmarking

```bash
# Run all 6 isolated pytest suites
python -m pytest -q tests/unit
python -m pytest -q services/detect/tests
python -m pytest -q services/segmentation/tests
python -m pytest -q services/pose/tests
python -m pytest -q services/classification/tests
python -m pytest -q services/obb/tests

# Run live concurrent benchmark
python scripts/benchmark.py --url http://127.0.0.1:8000 --image tests/fixtures/bus.jpg \
  --models detect,segmentation,pose,classification,obb --concurrency 4 --requests 12

# Run reproducible model validation (requires ultralytics + dataset YAML)
python scripts/run_yolo26s_eval.py
```

---

## Documentation Flow (Recommended Reading Order)

Follow this path to understand the product from requirements through live deployment:

| Step | Document | What You'll Find |
|---:|---|---|
| **1** | [docs/README.md](docs/README.md) | Documentation index & source-of-truth rules |
| **2** | [docs/01-product/prd-analysis.md](docs/01-product/prd-analysis.md) | Product requirements (`FR-001`–`035`, `NFR-001`–`016`), personas & scope |
| **3** | [docs/phase-1/index.html](docs/phase-1/index.html) | Interactive architecture, flows, UML use cases & API portal |
| **4** | [docs/phase-1/wireframes.html](docs/phase-1/wireframes.html) & [minimal-ui.html](docs/phase-1/minimal-ui.html) | 10-screen UI wireframes, error states & minimal workspace concept |
| **5** | [docs/02-architecture/architecture.md](docs/02-architecture/architecture.md) & [phase-1-api-contract.md](docs/02-architecture/phase-1-api-contract.md) | Service boundaries, ADRs, security & API contract |
| **6** | [docs/04-models/evaluation-report.md](docs/04-models/evaluation-report.md) | Weights, SHA-256, accuracy, confusion matrices & benchmarks |
| **7** | [docs/05-quality/failure-analysis.md](docs/05-quality/failure-analysis.md) & [traceability-audit.md](docs/05-quality/traceability-audit.md) | 5 documented failure cases/bottlenecks & full FR/NFR audit |
| **8** | [docs/03-delivery/roadmap.md](docs/03-delivery/roadmap.md) & [sprint-reports/](docs/03-delivery/sprint-reports/) | Agile roadmap, backlog & Sprint 1–9 reports (`S1`–`S9`) |
| **9** | [docs/00-governance/project-state.md](docs/00-governance/project-state.md) & [decisions-and-blockers.md](docs/00-governance/decisions-and-blockers.md) | Verified current state, ADRs & open blockers (`BL-01`–`BL-10`) |

---

## API Quick Reference

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health/live` · `/health/ready` | Gateway health (independent of individual model failures) |
| `GET` | `/api/v1/models` | Registered models, tasks, weights & input sizes |
| `GET` | `/api/v1/models/health` | Per-service readiness across all 5 workers |
| `POST` | `/api/v1/inference/image` | Multipart image + `models` → parallel fan-out (`200` ok/partial) |
| `POST` | `/api/v1/inference/video` | Multipart MP4 + `models` + `output_fps` + `max_frames` → `202` job |
| `GET` | `/api/v1/jobs/{id}` · `/results` | Video job progress & playable H.264 MP4 outputs |
| `GET` | `/api/v1/artifacts/{id}` | Opaque, path-contained image/video stream (1h TTL) |

---

## Repository Structure

```text
VisionMesh-AI/
├── packages/schemas/           # Shared versioned Pydantic v2 contracts
├── services/
│   ├── gateway/                # FastAPI gateway, validation, artifacts, SQLite jobs, ffmpeg runner
│   ├── frontend/               # Minimal monochrome web UI (live API-connected)
│   └── detect | segmentation | pose | classification | obb/
├── docker/                     # Self-contained Hub worker Dockerfile
├── infra/                      # Single-EC2 Terraform (t3.large, default VPC, Nginx proxy)
├── scripts/                    # Evaluation & concurrent benchmark runners
├── tests/                      # Unit/contract/resilience tests + smoke fixtures
├── docs/                       # PRD analysis, architecture, wireframes, eval, failure analysis, S1–S9
├── docker-compose.yml          # Local source build (offline ./models mount)
└── docker-compose.hub.yml      # One-command Docker Hub showcase compose
```

---

## Release History & License

`v0.1.0` (Foundation) · `v0.2.0` (Detection) · `v0.3.0` (Seg + Pose) · `v0.4.0` (Cls + OBB) · `v0.5.0` (Video Jobs + Live UI) · `v0.6.0` (Hardened Compose + Resilience) · `v0.7.0` (Eval/Bench Harnesses + Failure Analysis) · `v1.0.0` (Traceability Release) · `v1.1.0` (Live Docker Verification) · **`v1.2.0`** (YOLO26s, Playable H.264 MP4, Configurable FPS/Frames, Public Docker Hub & EC2).

**License:** Uses Ultralytics YOLO packages and pretrained weights under **AGPL-3.0**. See [decisions-and-blockers.md](docs/00-governance/decisions-and-blockers.md) (`BL-03`) for commercial licensing considerations.
