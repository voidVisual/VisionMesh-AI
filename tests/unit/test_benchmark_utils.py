from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from benchmark import percentile, summarize_latencies  # noqa: E402


def test_percentile_empty_and_single():
    assert percentile([], 50) == 0.0
    assert percentile([42.0], 95) == 42.0


def test_percentile_ordered_distribution():
    vals = [10.0, 20.0, 30.0, 40.0, 50.0]
    assert percentile(vals, 50) == 30.0
    assert percentile(vals, 95) == 48.0
    assert percentile(vals, 99) == 49.6


def test_summarize_latencies_computes_error_rate_and_rps():
    summary = summarize_latencies([100.0, 200.0, 300.0], total_seconds=2.0, errors=1)
    assert summary["requests"] == 4.0
    assert summary["errors"] == 1.0
    assert summary["error_rate_pct"] == 25.0
    assert summary["throughput_rps"] == 2.0
    assert summary["p50_ms"] == 200.0
