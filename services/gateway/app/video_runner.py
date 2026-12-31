from __future__ import annotations

import asyncio
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List

import cv2
import httpx
from visionmesh_schemas import JobState, ModelId, ModelRegistryEntry, SafeError

from .jobs import SQLiteJobStore


def extract_sampled_jpeg_frames(
    video_bytes: bytes,
    target_fps: int = 5,
    max_frames: int = 20,
) -> List[bytes]:
    """Decode MP4 bytes into evenly sampled JPEG frames bounded by max_frames."""
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
            tmp.write(video_bytes)
            tmp_path = Path(tmp.name)

        cap = cv2.VideoCapture(str(tmp_path))
        if not cap.isOpened():
            return []

        native_fps = cap.get(cv2.CAP_PROP_FPS) or float(target_fps)
        step = max(1, int(round(native_fps / max(1, target_fps))))

        frames: List[bytes] = []
        idx = 0
        while len(frames) < max_frames:
            ok, frame = cap.read()
            if not ok:
                break
            if idx % step == 0:
                encoded_ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
                if encoded_ok:
                    frames.append(buf.tobytes())
            idx += 1
        cap.release()
        return frames
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


async def _infer_frame_on_model(
    client: httpx.AsyncClient,
    job_id: str,
    frame_idx: int,
    frame_bytes: bytes,
    entry: ModelRegistryEntry,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    try:
        resp = await client.post(
            f"{entry.service_url.rstrip('/')}/infer",
            data={"request_id": f"{job_id}_f{frame_idx}"},
            files={"file": (f"frame_{frame_idx}.jpg", frame_bytes, "image/jpeg")},
        )
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        if resp.status_code != 200:
            return {
                "ok": False,
                "latency_ms": elapsed_ms,
                "error": {
                    "code": f"SERVICE_HTTP_{resp.status_code}",
                    "message": f"Model '{entry.id.value}' returned HTTP {resp.status_code}.",
                    "retryable": resp.status_code >= 500,
                },
            }
        body = resp.json()
        return {
            "ok": True,
            "model_version": body.get("model_version", entry.weight),
            "device": body.get("device", "cpu"),
            "latency_ms": float(body.get("latency_ms", elapsed_ms)),
            "predictions": body.get("predictions", []),
            "artifact_id": body.get("artifact_id"),
        }
    except httpx.TimeoutException:
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "ok": False,
            "latency_ms": elapsed_ms,
            "error": {"code": "SERVICE_TIMEOUT", "message": "Frame inference timed out.", "retryable": True},
        }
    except httpx.HTTPError:
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "ok": False,
            "latency_ms": elapsed_ms,
            "error": {"code": "SERVICE_UNAVAILABLE", "message": "Model service unavailable.", "retryable": True},
        }


async def run_video_job(
    job_id: str,
    video_bytes: bytes,
    selected_ids: List[ModelId],
    registry: Dict[ModelId, ModelRegistryEntry],
    job_store: SQLiteJobStore,
    sampled_fps: int = 5,
    max_frames: int = 12,
    timeout_seconds: float = 30.0,
) -> None:
    """Process sampled video frames concurrently across selected model services."""
    try:
        frames = await asyncio.to_thread(
            extract_sampled_jpeg_frames,
            video_bytes,
            sampled_fps,
            max_frames,
        )
        if not frames:
            job_store.update_progress(
                job_id,
                JobState.FAILED,
                processed_frames=0,
                total_frames=0,
                error=SafeError(
                    code="VIDEO_DECODE_FAILED",
                    message="Could not extract decodable frames from uploaded MP4.",
                    retryable=False,
                ),
            )
            return

        total = len(frames)
        job_store.update_progress(job_id, JobState.RUNNING, processed_frames=0, total_frames=total)

        per_model: Dict[str, Dict[str, Any]] = {
            mid.value: {
                "status": "ok",
                "model_version": registry[mid].weight,
                "device": "cpu",
                "latency_ms": 0.0,
                "predictions": [],
                "artifact_id": None,
                "frames_ok": 0,
                "frames_err": 0,
                "error": None,
            }
            for mid in selected_ids
        }

        mid_frame_idx = total // 2
        timeout = httpx.Timeout(timeout_seconds)
        async with httpx.AsyncClient(timeout=timeout) as client:
            for f_idx, frame_bytes in enumerate(frames):
                outcomes = await asyncio.gather(
                    *[
                        _infer_frame_on_model(client, job_id, f_idx, frame_bytes, registry[mid])
                        for mid in selected_ids
                    ]
                )
                for mid, res in zip(selected_ids, outcomes):
                    slot = per_model[mid.value]
                    slot["latency_ms"] = round(slot["latency_ms"] + res["latency_ms"], 2)
                    if res["ok"]:
                        slot["frames_ok"] += 1
                        slot["model_version"] = res["model_version"]
                        slot["device"] = res["device"]
                        # Prefer the richest / highest-confidence frame for preview
                        frame_score = sum(
                            float(p.get("score", 0.0))
                            for p in (res["predictions"] or [])
                            if isinstance(p, dict)
                        )
                        if slot["artifact_id"] is None or frame_score > slot.get("best_score", -1.0):
                            slot["best_score"] = frame_score
                            slot["artifact_id"] = res["artifact_id"]
                            slot["predictions"] = res["predictions"]
                    else:
                        slot["frames_err"] += 1
                        slot["error"] = res["error"]

                job_store.update_progress(
                    job_id,
                    JobState.RUNNING,
                    processed_frames=f_idx + 1,
                    total_frames=total,
                )

        ok_models = 0
        final_results: Dict[str, Any] = {}
        for mid_key, slot in per_model.items():
            if slot["frames_ok"] > 0:
                ok_models += 1
                final_results[mid_key] = {
                    "status": "ok",
                    "model_version": slot["model_version"],
                    "device": slot["device"],
                    "latency_ms": slot["latency_ms"],
                    "predictions": slot["predictions"],
                    "artifact_id": slot["artifact_id"],
                    "frames_processed": slot["frames_ok"],
                    "error": None,
                }
            else:
                final_results[mid_key] = {
                    "status": "error",
                    "model_version": slot["model_version"],
                    "device": slot["device"],
                    "latency_ms": slot["latency_ms"],
                    "predictions": None,
                    "artifact_id": None,
                    "frames_processed": 0,
                    "error": slot["error"] or {
                        "code": "VIDEO_INFERENCE_FAILED",
                        "message": "No frames succeeded for this model.",
                        "retryable": True,
                    },
                }

        if ok_models == len(selected_ids):
            final_state = JobState.COMPLETED
        elif ok_models > 0:
            final_state = JobState.PARTIAL
        else:
            final_state = JobState.FAILED

        job_store.update_progress(
            job_id,
            final_state,
            processed_frames=total,
            total_frames=total,
            results=final_results,
        )
    except Exception:
        job_store.update_progress(
            job_id,
            JobState.FAILED,
            error=SafeError(
                code="VIDEO_JOB_ERROR",
                message="Unexpected error while processing video job.",
                retryable=True,
            ),
        )
