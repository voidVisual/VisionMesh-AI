# Decisions and blockers

Recommendations in this document are proposed and are not approvals.

## Open blockers

| ID | Question | Impact | Needed from | Proposed next step | State |
|---|---|---|---|---|---|
| BL-01 | Local academic/demo, internal product, or public hosted product? | Determines security, availability, auth and licensing | Product owner | Choose target and exclusions | Open |
| BL-02 | Deadline and available engineering, ML and QA capacity? | 24 working-day estimate cannot be calendar commitment | Product owner | Re-estimate after Sprint 1 | Open |
| BL-03 | Can project comply with AGPL-3.0 or is commercial licensing needed? | Local `pyproject.toml` confirms AGPL-3.0; constrains redistribution/closed-source use | Product owner / legal | Decide before redistributing package or weights | Open |
| BL-04 | Which labeled datasets are available and what use is permitted? | Starter YAMLs found in local Ultralytics (`coco128`, `coco128-seg`, `coco8-pose`, `dota128` ~49 MB); Classification subset still needed | ML owner | Approve manifest, Cls subset and access plan | Open |
| BL-05 | What CPU, GPU, VRAM, RAM, disk and OS are available? | Determines model sizes, concurrency and video limits | Engineering | Test actual host | Open |
| BL-06 | Is short-video P0 for first release? | Expands jobs, queueing, retention and test scope | Product owner | Confirm release gate | Open |
| BL-07 | What does production level mean: local reproducible demo or operated service? | Current PRD defers auth, tenancy, Kubernetes and distributed GPU | Product owner | Define deployment boundary and threat model | Open |
| BL-08 | What quality and latency thresholds define success? | No thresholds are supplied | Product and engineering | Measure baseline then approve targets | Open |
| BL-09 | Are the five YOLO11 task variants mandatory? | Local Ultralytics has both YOLO11 and YOLO26 configs for all five tasks | Product and ML owner | Keep YOLO11 as baseline pending short YOLO26 comparison | Open |
| BL-10 | Who owns each workstream? | Capacity and accountability unspecified | Delivery lead | Assign directly responsible owners | Open |

## Proposed architecture decisions

| ID | Proposal | Rationale |
|---|---|---|
| ADR-001 | Five independent task services behind one gateway | Matches PRD; supports independent versioning and failure isolation |
| ADR-002 | CPU-compatible Compose baseline; optional measured GPU profile | Portable starting point; hardware fit remains to be proved |
| ADR-003 | Synchronous image inference and bounded async video jobs | Matches PRD and keeps long video work outside request lifetime |
| ADR-004 | Preserve per-model status and errors in aggregate response | Required for partial success |
| ADR-005 | Establish local release baseline before external deployment features | Scope must be decided before production exposure |
| ADR-006 | Evaluate PyTorch baseline vs optional ONNXRuntime/OpenCV-DNN CPU workers | Local Ultralytics `examples/python/ONNXRuntime/` supports all 5 tasks; may shrink CPU image size and latency |

## Research notes

- Verified local repository `C:\Users\omgho\OneDrive\Desktop\ultralytics`: contains YOLO11 & YOLO26 configs for all 5 tasks, 54 dataset YAMLs (including `coco128`, `coco128-seg`, `coco8-pose`, `dota128`), 15 Dockerfiles (`Dockerfile-cpu`, `Dockerfile-export`, `Dockerfile-runner-cpu`), sample images (`bus.jpg`, `zidane.jpg`), `examples/python/ONNXRuntime/`, `examples/python/OpenCV-DNN/`, and `ultralytics/solutions/inference.py`. No `.pt`/`.onnx` weights verified on disk.
- Local `pyproject.toml` confirms `AGPL-3.0` license and `requires-python >= 3.8`.

- Ultralytics documents YOLO11 for detect, segment, classify, pose and OBB and lists YOLO26 as newest: https://docs.ultralytics.com/models
- Ultralytics says YOLO11/package are available under AGPL-3.0; closed-source use needs Enterprise licensing unless another applicable agreement grants rights: https://docs.ultralytics.com/
- COCO contains detection, segmentation and person keypoint data: https://cocodataset.org/
- DOTA is aerial imagery with oriented annotations: https://captain-whu.github.io/DOTA/

Recheck terms against exact artifacts and intended distribution before release.
