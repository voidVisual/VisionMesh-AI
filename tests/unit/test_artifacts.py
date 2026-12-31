from __future__ import annotations

import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services" / "gateway"))

from app.artifacts import LocalArtifactStore  # noqa: E402


def test_save_and_retrieve_opaque_artifact(tmp_path):
    store = LocalArtifactStore(tmp_path, ttl_seconds=60)
    art_id = store.save(b"jpeg-bytes", "image/jpeg", prefix="art_det")
    assert art_id.startswith("art_det_")
    loaded = store.get(art_id)
    assert loaded == (b"jpeg-bytes", "image/jpeg")


@pytest.mark.parametrize(
    "bad_id",
    [
        "../etc/passwd",
        "..\\windows\\system32",
        "art/../../secret",
        "a",
        "bad id with spaces",
        "nonexistent_id_1234",
    ],
)
def test_path_traversal_and_invalid_ids_rejected(tmp_path, bad_id):
    store = LocalArtifactStore(tmp_path, ttl_seconds=60)
    assert store.get(bad_id) is None


def test_expired_artifact_returns_none_and_cleans_up(tmp_path):
    store = LocalArtifactStore(tmp_path, ttl_seconds=0)
    art_id = store.save(b"old-data", "image/png")
    time.sleep(0.05)
    assert store.get(art_id) is None
    assert list(tmp_path.glob("*")) == []


def test_cleanup_expired_purges_all_stale_files(tmp_path):
    store = LocalArtifactStore(tmp_path, ttl_seconds=0)
    store.save(b"one", "image/jpeg")
    store.save(b"two", "image/png")
    time.sleep(0.05)
    removed = store.cleanup_expired()
    assert removed == 2
    assert list(tmp_path.glob("*")) == []


def test_shared_volume_fallback_serves_worker_artifact(tmp_path):
    """Simulate a sibling worker writing directly to /data/artifacts without gateway index entry."""
    worker_file = tmp_path / "art_det_123456789abc.jpg"
    worker_file.write_bytes(b"\xff\xd8\xffworker-rendered-jpeg")
    store = LocalArtifactStore(tmp_path, ttl_seconds=3600)
    loaded = store.get("art_det_123456789abc")
    assert loaded == (b"\xff\xd8\xffworker-rendered-jpeg", "image/jpeg")
