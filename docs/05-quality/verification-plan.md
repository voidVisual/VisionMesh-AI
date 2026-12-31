# Verification and release evidence plan

## Test layers

| Layer | Coverage | Evidence |
|---|---|---|
| Unit | Validators, adapters, aggregation, errors and job state | Automated result |
| Contract | Gateway and each service schemas | Contract run |
| Integration | Compose networking, routing, artifacts and job lifecycle | Clean-environment record |
| Resilience | Stop/crash/timeout service, overload, restart | Failure report and partial-success evidence |
| UI | Keyboard, upload, selection, progress, comparison, JSON | Browser report |
| Model quality | Five labeled task-specific sets | Five reproducible reports |
| Performance | Cold/warm, sequential/parallel, multi-user and stability | Hardware/workload benchmark report |
| Security | Upload decode limits, traversal, artifact IDs, dependency/image scan | Findings and remediation |

## Benchmark matrix

Use fixed fixtures (initial smoke assets available locally: `ultralytics/assets/bus.jpg` and `zidane.jpg`; starter eval YAMLs: `coco128`, `coco128-seg`, `coco8-pose`, `dota128` totaling ~49 MB — note `coco128` reuses `train2017` for val, so use only for smoke/baseline, not unbiased generalization claims) and record hardware, device, model/software versions, concurrency, request count, warm-up, duration and resource use.

| ID | Scenario |
|---|---|
| BM-001 | One model, one user |
| BM-002 | Five models sequential baseline |
| BM-003 | Five models parallel |
| BM-004 | Single model at five concurrent users |
| BM-005 | Multi-model at five users |
| BM-006 | Multi-model at ten users |
| BM-007 | Stress at twenty users, bounded by safe capacity |
| BM-008 | Stability at five users |
| BM-009 | Cold start and first inference |
| BM-010 | Warm inference |
| BM-011 | One unavailable model |
| BM-012 | Short video at approved limits |
| BM-013 | Mixed image/video load |
| BM-014 | CPU versus GPU if supported |

Report p50/p95/p99, request throughput and model-inference throughput separately, timeout/error rates, queue wait, per-service latency, CPU/RAM/GPU/VRAM, disk and artifact growth.

## Negative cases

Unsupported or spoofed type, corrupt media, oversized bytes, decoded pixel bomb, empty/duplicate/unknown selection, missing weights, unavailable model, timeout, full queue, expired artifact, interrupted video, traversal and concurrent requests. Successful empty predictions must remain distinguishable from failure.

## Release gate

Approved scope; all approved P0 acceptance criteria evidenced; five service and gateway contracts pass; partial success proven; image and approved video workflows work; clean Compose launch documented; five evaluation reports and benchmark report are reproducible; three bottleneck/failure cases documented; no unresolved critical security issue or licensing/data blocker; docs match shipped behavior; release owner signs evidence index.

Store compact evidence under docs/05-quality/evidence. Do not commit restricted data, model weights or secrets without explicit license and repository approval.
