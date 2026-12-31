# Failure & bottleneck analysis (Sprint 7 / VM-023)

Three verified architectural bottlenecks / failure modes documented from code inspection and local host inventory (no fabricated benchmark numbers).

## FA-01: Non-canceling HTTP timeout leaves worker compute running

- **Scenario:** Gateway dispatches `POST /infer` with a 30s HTTPX timeout (`services/gateway/app/main.py`). When a model worker runs slowly past 30s, the gateway returns `SERVICE_TIMEOUT` and preserves sibling results (`200 partial`).
- **Root cause:** Canceling an HTTP client connection does not interrupt a synchronous PyTorch/YOLO forward pass inside the worker thread/process.
- **Impact:** Under repeated client retries, zombie inference calls accumulate and saturate CPU/VRAM, causing cascading timeouts.
- **Mitigation:** Disable automatic inference retries (already enforced in gateway), bound gateway concurrency (`MAX_INFLIGHT_REQUESTS=4`), and add a per-worker inference semaphore / request-scoped cancellation check before releasing a real GPU worker into production.

## FA-02: CPU-only PyTorch runtime & container footprint (`RTX 4050 6 GB` unused locally)

- **Scenario:** Host inventory (`VM-003`) detected an `NVIDIA GeForce RTX 4050 Laptop GPU (6141 MiB)` alongside CPU-only `torch 2.8.0+cpu` and no `ultralytics` or `onnxruntime`.
- **Root cause:** Five separate PyTorch containers multiply image size, RAM pressure, and cold-start latency (`mem_limit: 1536m` each ≈ 7.5 GB aggregate budget hypothesis).
- **Impact:** Slower CPU-bound inference across 5 concurrent models and high disk/memory footprint on laptops or small hosts.
- **Mitigation:** Follow `ADR-006` — benchmark **ONNXRuntime / OpenCV-DNN CPU** (`examples/python/ONNXRuntime/` from local Ultralytics) vs PyTorch CPU vs CUDA-enabled RTX 4050 profile using `scripts/benchmark.py` (`BM-014`) before locking production runtime.

## FA-03: OBB domain mismatch & `coco128` train/val overlap risk

- **Scenario:** `yolo11n-obb.pt` is trained on **DOTA** aerial/satellite imagery. On ordinary ground-level photos (like `bus.jpg` or `zidane.jpg`), it routinely returns `predictions: []`. Separately, `coco128.yaml` reuses `train2017` images for both `train` and `val`.
- **Root cause:** Domain shift (top-down aerial vs eye-level camera) and starter-dataset split reuse.
- **Impact:** Users may misinterpret empty OBB outputs as a bug; evaluators may overstate model generalization if `coco128` metrics are presented as unbiased validation scores.
- **Mitigation:** UI explicitly distinguishes valid empty predictions (`status: "ok"`, `0 predictions`) from failures (implemented in `services/frontend/` & `services/obb/`). `docs/04-models/dataset-manifests.md` explicitly flags `coco128` as smoke/baseline only and requires held-out splits for final quality claims.

## FA-04: Cross-container artifact index miss (`404` broken images — fixed live)

- **Scenario:** During live 5-model UI testing (`238.46 ms` total), all 5 workers succeeded and wrote annotated JPEGs to `/data/artifacts/`, yet the browser showed broken images (`HTTP 404`).
- **Root cause:** `LocalArtifactStore.get()` checked only the gateway container's in-memory `_index` dict, which had no entries for files written by sibling worker containers.
- **Optimization / Fix:** Added safe disk fallback in `services/gateway/app/artifacts.py` (regex ID check, strict path containment, mtime TTL expiry). Verified live: `ARTIFACT_HTTP=200` + regression test added (`58 passed`).

## FA-05: CPU contention & burst backpressure (`BM-003` vs `BM-004` vs `BM-005`)

- **Scenario:** Under `BM-005` (4 concurrent users × 5 models = 20 simultaneous inferences on CPU), p50 latency jumped **`3.57×`** (`272.78 ms` → `973.62 ms`) while throughput plateaued (`3.54` → `3.89 req/s`). Under `BM-004` (5 users), `11/15` requests returned `429 CAPACITY_EXCEEDED`.
- **Root cause:** Shared host CPU cores saturated by 5 concurrent PyTorch workers; `MAX_INFLIGHT_REQUESTS=4` intentionally shed burst traffic to prevent OOM/thrashing.
- **Optimization:** Enable CUDA GPU override on the host `RTX 4050 6 GB`, benchmark ONNXRuntime CPU (`ADR-006`), or introduce request queuing / horizontal worker scaling with measured concurrency limits.
