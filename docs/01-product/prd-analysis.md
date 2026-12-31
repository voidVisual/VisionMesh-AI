# Product requirements analysis

Input: VisionMesh_AI_PRD_Formatted.docx, version 1.0, draft for approval, 2026-12-31.

## Product outcome

Offer one interface for image and short-video inference over independent vision services. Users choose tasks, submit media, compare annotated outputs and timings, and inspect a unified response. A model failure must not discard successful sibling results.

## Users

| Persona | Desired outcome |
|---|---|
| Evaluator | Reproduce deployment and inspect model, benchmark and failure evidence |
| Vision user | Upload media, select capabilities and compare results without coding |
| Developer/operator | Configure, test, monitor and update model services independently |

## MVP baseline from PRD

Five tasks: detection, instance segmentation, pose, classification, oriented detection. Accept JPEG/PNG/WebP images and MP4 short videos. Support single and multiple selection, parallel dispatch, aggregation, annotated results, per-service latency/health, raw JSON, partial results, bounded deadlines, Docker Compose, evaluation, concurrent benchmarks and failure analysis.

Recommended but not release-critical unless approved: preview, select-all, confidence thresholds, exports, video progress and optional metrics.

Deferred by PRD: authentication, billing, multi-tenancy, live streams, tracking, custom training, Kubernetes and distributed GPU infrastructure.

## Requirement groups and evidence

| IDs | Capability | Evidence |
|---|---|---|
| FR-001–005 | Upload and validation | Valid input accepted; unsupported type 415; corrupt input 422; byte and decoded-size bounds |
| FR-006–009 | Selection and invocation | Only selected services called once; empty/unknown selections rejected |
| FR-010–017 | Task pipelines | Task-correct schema; service owns preprocessing, inference and postprocessing |
| FR-018–021 | Gateway and aggregation | One entry point; allowed IDs; concurrent fan-out; one outcome per selected model |
| FR-022–027 | Results and interface | Visual output, comparison, latency, health and raw JSON |
| FR-028–029 | Resilience | Successful results survive sibling failure; timeout bounded and attributed |
| FR-030–035 | Optional features | Prioritize only after P0 scope is confirmed |

Non-functional groups: modularity/scaling (NFR-001,002,012), resilience/performance/resource bounds (003–006), portability and reproducibility (007–009,015), security and observability (010,011,013), tests and docs (014,016).

## User journeys

1. Image: upload, validate, select tasks, run, compare results, inspect latency and JSON.
2. Video: submit bounded media, receive job ID, poll state, inspect progress and playable outputs.
3. Failure: one model times out; gateway returns other successes and a model-specific error.
4. Operator: inspect per-model health and metadata, stop one service, confirm other service results remain available.

## Gaps to resolve

- Video is P0 in PRD but cancellation is P2; approve queue, progress and interrupted-job behavior.
- Define “short video”, decoded pixel cap, sampled frame policy, deadline and retention.
- Proposed 100/200 samples are starter subsets, not broad quality claims.
- Classification/ImageNet metrics are not comparable with COCO task metrics or DOTA OBB.
- Separate gateway readiness from optional model availability.
- Define weight acquisition, checksums, licensing and whether artifacts can be redistributed.
- Public exposure requires expanded privacy, auth, abuse, threat and operational requirements.

Every backlog item must link FR/NFR IDs and an acceptance artifact. Done means evidence is linked, not merely code written.
