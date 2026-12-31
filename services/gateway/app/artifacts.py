from __future__ import annotations

import re
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple

_SAFE_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{8,64}$")

_EXT_BY_MIME = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "video/mp4": ".mp4",
}


@dataclass(frozen=True)
class ArtifactMeta:
    artifact_id: str
    path: Path
    media_type: str
    expires_at: float


class LocalArtifactStore:
    """Opaque-ID artifact storage with strict path containment and TTL expiry."""

    def __init__(self, root_dir: Path, ttl_seconds: int = 3600) -> None:
        self._root = root_dir.resolve()
        self._root.mkdir(parents=True, exist_ok=True)
        self._ttl_seconds = ttl_seconds
        self._index: Dict[str, ArtifactMeta] = {}

    def save(self, data: bytes, media_type: str, prefix: str = "art") -> str:
        ext = _EXT_BY_MIME.get(media_type, ".bin")
        artifact_id = f"{prefix}_{uuid.uuid4().hex[:16]}"
        target = (self._root / f"{artifact_id}{ext}").resolve()
        self._ensure_contained(target)
        target.write_bytes(data)
        self._index[artifact_id] = ArtifactMeta(
            artifact_id=artifact_id,
            path=target,
            media_type=media_type,
            expires_at=time.time() + self._ttl_seconds,
        )
        return artifact_id

    def get(self, artifact_id: str) -> Optional[Tuple[bytes, str]]:
        if not _SAFE_ID_RE.match(artifact_id):
            return None
        meta = self._index.get(artifact_id)
        if meta is not None:
            if time.time() > meta.expires_at:
                self._delete_quietly(artifact_id, meta.path)
                return None
            resolved = meta.path.resolve()
            try:
                self._ensure_contained(resolved)
            except ValueError:
                return None
            if not resolved.exists():
                return None
            return resolved.read_bytes(), meta.media_type

        # Fallback: look up opaque artifact written by a worker container to the shared volume
        for mime, ext in _EXT_BY_MIME.items():
            candidate = (self._root / f"{artifact_id}{ext}").resolve()
            try:
                self._ensure_contained(candidate)
            except ValueError:
                return None
            if candidate.is_file():
                age_s = time.time() - candidate.stat().st_mtime
                if age_s > self._ttl_seconds:
                    self._delete_quietly(artifact_id, candidate)
                    return None
                return candidate.read_bytes(), mime
        return None

    def cleanup_expired(self) -> int:
        """Delete expired artifacts from disk and index; returns count removed."""
        now = time.time()
        expired_ids = [aid for aid, meta in self._index.items() if now > meta.expires_at]
        for aid in expired_ids:
            meta = self._index.get(aid)
            if meta is not None:
                self._delete_quietly(aid, meta.path)
        return len(expired_ids)

    def _ensure_contained(self, target: Path) -> None:
        if self._root not in target.parents:
            raise ValueError("Path escapes artifact root directory.")

    def _delete_quietly(self, artifact_id: str, path: Path) -> None:
        self._index.pop(artifact_id, None)
        try:
            if path.exists():
                path.unlink()
        except OSError:
            pass
