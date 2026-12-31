"""Concurrent benchmark runner for VisionMesh AI (Sprint 7 / VM-022).

Measures actual p50 / p95 / p99 latencies, request throughput, and error rates
against a running VisionMesh AI gateway for scenarios BM-001 through BM-011.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import time
from pathlib import Path
from typing import Dict, List

import httpx


def percentile(values: List[float], pct: float) -> float:
    """Compute linear-interpolated percentile (0..100). Returns 0.0 for empty input."""
    if not values:
        return 0.0
    ordered = sorted(values)
    k = (len(ordered) - 1) * (pct / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return round(ordered[int(k)], 2)
    return round(ordered[f] + (ordered[c] - ordered[f]) * (k - f), 2)


def summarize_latencies(latencies_ms: List[float], total_seconds: float, errors: int) -> Dict[str, float]:
    total_reqs = len(latencies_ms) + errors
    rps = round(total_reqs / total_seconds, 2) if total_seconds > 0 else 0.0
    error_rate = round((errors / total_reqs) * 100.0, 2) if total_reqs > 0 else 0.0
    return {
        "requests": float(total_reqs),
        "errors": float(errors),
        "error_rate_pct": error_rate,
        "throughput_rps": rps,
        "p50_ms": percentile(latencies_ms, 50),
        "p95_ms": percentile(latencies_ms, 95),
        "p99_ms": percentile(latencies_ms, 99),
    }


async def run_benchmark(
    gateway_url: str,
    image_path: Path,
    models: str,
    concurrency: int,
    requests: int,
    timeout_s: float,
) -> Dict[str, object]:
    img_bytes = image_path.read_bytes()
    sem = asyncio.Semaphore(concurrency)
    latencies: List[float] = []
    errors = 0

    async def _one(client: httpx.AsyncClient) -> None:
        nonlocal errors
        async with sem:
            t0 = time.perf_counter()
            try:
                resp = await client.post(
                    f"{gateway_url.rstrip('/')}/api/v1/inference/image",
                    files={"file": (image_path.name, img_bytes, "image/jpeg")},
                    data={"models": models},
                )
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                if resp.status_code == 200:
                    latencies.append(elapsed_ms)
                else:
                    errors += 1
            except httpx.HTTPError:
                errors += 1

    wall_start = time.perf_counter()
    async with httpx.AsyncClient(timeout=httpx.Timeout(timeout_s)) as client:
        await asyncio.gather(*[_one(client) for _ in range(requests)])
    wall_s = time.perf_counter() - wall_start

    return {
        "gateway_url": gateway_url,
        "models": models,
        "concurrency": concurrency,
        "wall_seconds": round(wall_s, 3),
        "summary": summarize_latencies(latencies, wall_s, errors),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark VisionMesh AI gateway.")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--image", default="tests/fixtures/bus.jpg")
    parser.add_argument("--models", default="detect,segmentation,pose,classification,obb")
    parser.add_argument("--concurrency", type=int, default=5)
    parser.add_argument("--requests", type=int, default=20)
    parser.add_argument("--timeout", type=float, default=35.0)
    parser.add_argument("--out", default="docs/05-quality/evidence/benchmark.json")
    args = parser.parse_args()

    result = asyncio.run(
        run_benchmark(
            gateway_url=args.url,
            image_path=Path(args.image),
            models=args.models,
            concurrency=args.concurrency,
            requests=args.requests,
            timeout_s=args.timeout,
        )
    )
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
