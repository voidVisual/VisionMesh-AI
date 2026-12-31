# VisionMesh AI project state

As of: 2026-12-31  
Overall state: All 7 containers live (5/5 ready), real eval + confusion matrices + benchmarks recorded  
Current sprint: S9 Live Docker & Evaluation Complete (`v1.1.0`)  
Release: **`v1.1.0`** (preceded by `v1.0.0`–`v0.1.0`)

## Verified baseline

| Area | State | Evidence |
|---|---|---|
| Product input | Available | VisionMesh_AI_PRD_Formatted.docx v1.0, draft for approval, dated 2026-12-31 |
| Source implementation | Full MVP stack implemented (backend + frontend + video job store) | `packages/schemas/`, `services/{gateway,frontend,detect,segmentation,pose,classification,obb}/`, `tests/fixtures/{bus,zidane}.jpg` |
| Architecture and stack | Proposed + Phase 1 portal live | `docs/phase-1/index.html` live on `http://127.0.0.1:8765/`; `ADR-001`–`ADR-006` proposed |
| Model artifacts and datasets | All 5 weights pinned + 4 tasks evaluated | `./models/yolo11n*.pt` SHA-256 recorded; `eval-report.json` + 4 `confusion_matrix.svg` plots saved (`docs/04-models/evaluation-report.md`); Classification eval awaits subset (`BL-04`) |
| Tests, benchmarks and evaluation | Live Docker benchmarks + 67/67 tests + `model.val()` | `BM-001` detect CPU: **p50 97.84 ms / p95 106.48 ms / 9.04 rps**; 5-model parallel: **530.6 ms total**; detect `mAP50=0.674`, seg mask `mAP50=0.623`, pose OKS `mAP50=0.764`, OBB `mAP50=0.954` |
| Deployment | All 7 containers live (`5/5 ready`) | `frontend`, `gateway`, `detect`, `segmentation`, `pose`, `classification`, `obb` (~1.64 GiB total RAM) on Docker `29.10.2` |
| Schedule | S1–S8 delivered | Eight sprint reports (`S1.md`–`S8.md`) and GitHub release tags `v0.1.0`–`v1.0.0` |

This is a workspace baseline, not a claim that work does not exist elsewhere.

## Next actions

| ID | Action | Owner | State | Exit evidence |
|---|---|---|---|---|
| ACT-01 | Confirm audience, demonstration context, local-only versus externally deployed target | Product owner | Blocked | Written scope decision |
| ACT-02 | Confirm deadline, team capacity and sprint length | Product owner / delivery lead | Blocked | Approved delivery baseline |
| ACT-03 | Resolve Ultralytics and weight licensing | Product owner / legal | Blocked | License route and redistribution terms |
| ACT-04 | Confirm CPU/GPU host and resource budget | Engineering | Blocked | Host inventory and smoke result |
| ACT-05 | Confirm labeled data access and permitted use for all tasks | ML owner | Blocked | Dataset manifests and terms |
| ACT-06 | Approve P0 scope, especially video as release-critical | Product owner | Blocked | Written priority decision |
| ACT-07 | Set accuracy and latency targets after baseline measurement | Product and engineering | Not started | Workload-specific approved thresholds |
| ACT-08 | Establish implementation repo and validate one vertical slice | Engineering | Not started | Clean checkout and acceptance evidence |

## State rules

Use Not started, In progress, Blocked, Done or Deferred. Done requires verifiable evidence. Record actual dates in ISO format. Never turn proposed PRD limits into production SLOs without measurement and approval. Save sprint snapshots under docs/03-delivery/sprint-reports once work starts.

## UI design update

The monochrome inference workspace concept is available at docs/phase-1/minimal-ui.html. It includes a synthetic input, illustrative per-task output examples and a sample JSON envelope; it does not call the gateway or report live model results. Detailed behavior states remain in docs/phase-1/wireframes.html. The implemented frontend backlog item remains open until the actual API-connected screen meets its acceptance criteria.
