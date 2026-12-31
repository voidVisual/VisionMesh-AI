# Sprint report S9 — Live Docker Compose & Benchmark Verification (`v1.1.0`)

Dates: 2026-12-31  
Environment: Docker Engine `29.10.2`, Docker Compose `v5.8.1`, Docker Desktop (`16 CPUs`, `7.63 GiB RAM`).  
Release increment: **`v1.1.0`** (live `frontend`, `gateway`, and `detect` verified end-to-end with real `yolo11n.pt` weights!).

## Key real-world discoveries & fixes

1. **`ultralytics/ultralytics:latest-cpu` runs Python 3.14:** Exact old pins (`pillow==11.2.1`, `pydantic==2.8.2`) triggered source builds and failed. Updated all 5 worker `requirements.txt` files to compatible ranges (`>=`).
2. **Air-gapped worker weight loading:** Because `visionmesh-internal` uses `internal: true` (no outbound internet), `YOLO("yolo11n.pt")` cannot auto-download inside the container. Fixed by mounting `./models:/models:ro` (offline pre-downloaded `yolo11n.pt`, 5.61 MB, gitignored) with `MODEL_WEIGHT_PATH=/models/yolo11n.pt`.

## Real measured latency & throughput (CPU inside Docker)

Fixture: `tests/fixtures/bus.jpg` (137 KB) • Model: `yolo11n.pt` (`device: cpu`, `imgsz: 640`)

| Scenario | Concurrency | Requests | Errors | Throughput | p50 | p95 | p99 | Evidence |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Cold first inference | 1 | 1 | 0 | — | 6127.7 ms (total) / 194.51 ms (infer) | — | — | Real detections: `bus 0.94`, 4x `person` (`0.89`, `0.88`, `0.86`, `0.62`) |
| **`BM-001`** Warm single | 1 | 10 | 0 (`0%`) | **`9.04 req/s`** | **`97.84 ms`** | **`106.48 ms`** | **`107.10 ms`** | `docs/05-quality/evidence/bm-001-detect-cpu.json` |
| **`BM-004`** 5 concurrent users | 5 | 15 | 11 (`73.33%` backpressure `429`) | **`32.30 req/s`** | **`262.71 ms`** | **`368.59 ms`** | **`378.03 ms`** | `docs/05-quality/evidence/bm-004-detect-5u-cpu.json` |

*(Note: In `BM-004`, the 11 rejections verify the gateway's `MAX_INFLIGHT_REQUESTS=4` guardrail actively protects CPU workers under burst load.)*

## Real container memory usage (post-benchmark)

| Container | CPU % | RAM Usage / Limit | % of Limit |
|---|---:|---|---:|
| `visionmeshai-frontend-1` | 0.02% | `15.89 MiB / 256 MiB` | 6.21% |
| `visionmeshai-gateway-1` | 0.19% | `60.35 MiB / 512 MiB` | 11.79% |
| `visionmeshai-detect-1` | 0.15% | `292 MiB / 1.5 GiB` | 19.01% |
