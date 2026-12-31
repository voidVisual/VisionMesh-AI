from __future__ import annotations

import json
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from visionmesh_schemas import JobState, JobStatusResponse, SafeError


class SQLiteJobStore:
    """Persistent async video job metadata store with restart-interruption recovery."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self._db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    models_json TEXT NOT NULL,
                    sampled_fps INTEGER NOT NULL,
                    processed_frames INTEGER NOT NULL DEFAULT 0,
                    total_frames INTEGER NOT NULL DEFAULT 0,
                    progress_pct REAL NOT NULL DEFAULT 0.0,
                    results_json TEXT,
                    error_json TEXT,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                )
                """
            )
            conn.commit()

    def has_active_job(self) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM jobs WHERE status IN (?, ?) LIMIT 1",
                (JobState.QUEUED.value, JobState.RUNNING.value),
            ).fetchone()
            return row is not None

    def create_job(self, model_ids: List[str], sampled_fps: int) -> JobStatusResponse:
        now = time.time()
        job_id = f"job_{uuid.uuid4().hex[:12]}"
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO jobs (
                    job_id, status, models_json, sampled_fps,
                    processed_frames, total_frames, progress_pct,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, 0, 0, 0.0, ?, ?)
                """,
                (job_id, JobState.QUEUED.value, json.dumps(model_ids), sampled_fps, now, now),
            )
            conn.commit()
        return JobStatusResponse(job_id=job_id, status=JobState.QUEUED, sampled_fps=sampled_fps)

    def get_job(self, job_id: str) -> Optional[JobStatusResponse]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
        if row is None:
            return None
        err = SafeError(**json.loads(row["error_json"])) if row["error_json"] else None
        return JobStatusResponse(
            job_id=row["job_id"],
            status=JobState(row["status"]),
            sampled_fps=int(row["sampled_fps"]),
            processed_frames=int(row["processed_frames"]),
            total_frames=int(row["total_frames"]),
            progress_pct=float(row["progress_pct"]),
            error=err,
        )

    def get_results(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
        if row is None:
            return None
        return {
            "job_id": row["job_id"],
            "status": row["status"],
            "sampled_fps": int(row["sampled_fps"]),
            "results": json.loads(row["results_json"]) if row["results_json"] else {},
            "error": json.loads(row["error_json"]) if row["error_json"] else None,
        }

    def update_progress(
        self,
        job_id: str,
        status: JobState,
        processed_frames: int = 0,
        total_frames: int = 0,
        results: Optional[Dict[str, Any]] = None,
        error: Optional[SafeError] = None,
    ) -> None:
        pct = 0.0
        if total_frames > 0:
            pct = round(min(100.0, (processed_frames / total_frames) * 100.0), 1)
        elif status == JobState.COMPLETED:
            pct = 100.0
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE jobs
                SET status = ?,
                    processed_frames = ?,
                    total_frames = ?,
                    progress_pct = ?,
                    results_json = COALESCE(?, results_json),
                    error_json = COALESCE(?, error_json),
                    updated_at = ?
                WHERE job_id = ?
                """,
                (
                    status.value,
                    processed_frames,
                    total_frames,
                    pct,
                    json.dumps(results) if results is not None else None,
                    error.model_dump_json() if error is not None else None,
                    time.time(),
                    job_id,
                ),
            )
            conn.commit()

    def mark_interrupted_jobs_failed(self) -> int:
        """PRD restart rule: mark QUEUED/RUNNING jobs FAILED on gateway startup."""
        err = SafeError(
            code="INTERRUPTED_BY_RESTART",
            message="Video job was interrupted by gateway restart. Please resubmit.",
            retryable=True,
        )
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE jobs
                SET status = ?, error_json = ?, updated_at = ?
                WHERE status IN (?, ?)
                """,
                (
                    JobState.FAILED.value,
                    err.model_dump_json(),
                    time.time(),
                    JobState.QUEUED.value,
                    JobState.RUNNING.value,
                ),
            )
            conn.commit()
            return cur.rowcount or 0
