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
