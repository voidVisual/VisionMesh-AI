from __future__ import annotations

import asyncio
import subprocess
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import httpx
from visionmesh_schemas import JobState, ModelId, ModelRegistryEntry, SafeError

from .artifacts import LocalArtifactStore
from .jobs import SQLiteJobStore


def extract_full_length_frames(
    video_bytes: bytes,
    max_frames: int = 36,
) -> Tuple[List[bytes], float, float]:
    """Sample frames evenly across the ENTIRE video duration.

    Returns (jpeg_frames, duration_seconds, output_fps).
    """
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
            tmp.write(video_bytes)
            tmp_path = Path(tmp.name)

        cap = cv2.VideoCapture(str(tmp_path))
        if not cap.isOpened():
            return [], 0.0, 1.0

        native_fps = float(cap.get(cv2.CAP_PROP_FPS) or 12.0)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        duration_s = round(total_frames / max(native_fps, 0.1), 2) if total_frames > 0 else 0.0

        if total_frames > 0 and total_frames > max_frames:
            target_indices = {
                int(round(i * (total_frames - 1) / (max_frames - 1)))
                for i in range(max_frames)
            }
        else:
            target_indices = None

        frames: List[bytes] = []
        idx = 0
        while len(frames) < max_frames:
            ok, frame = cap.read()
            if not ok:
                break
            if target_indices is None or idx in target_indices:
                ok_enc, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
                if ok_enc:
                    frames.append(buf.tobytes())
            idx += 1
        cap.release()

        if duration_s <= 0.0:
            duration_s = round(len(frames) / max(native_fps, 1.0), 2)
        out_fps = round(max(1.0, min(15.0, len(frames) / max(duration_s, 0.5))), 2)
        return frames, duration_s, out_fps
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def encode_jpegs_to_h264_mp4(
    jpeg_frames: List[bytes],
    artifact_dir: Path,
    model_key: str,
    input_fps: float,
    output_fps: float = 24.0,
) -> Optional[str]:
    """Encode annotated JPEG sequence to browser-playable H.264 MP4 at user output_fps."""
    if not jpeg_frames:
        return None
    artifact_dir.mkdir(parents=True, exist_ok=True)
    artifact_id = f"art_vid_{model_key}_{uuid.uuid4().hex[:10]}"
    out_path = artifact_dir / f"{artifact_id}.mp4"
    cmd = [
        "ffmpeg",
        "-y",
        "-loglevel", "error",
        "-f", "image2pipe",
        "-vcodec", "mjpeg",
        "-framerate", str(max(0.5, input_fps)),
        "-i", "-",
        "-vf", f"scale=trunc(iw/2)*2:trunc(ih/2)*2,fps={max(1, min(30, int(round(output_fps))))}",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(out_path),
    ]
    try:
        proc = subprocess.run(
            cmd,
            input=b"".join(jpeg_frames),
            capture_output=True,
            timeout=60,
            check=False,
        )
        if proc.returncode == 0 and out_path.exists() and out_path.stat().st_size > 0:
            return artifact_id
    except (OSError, subprocess.SubprocessError):
        pass
    return None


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
    artifact_store: LocalArtifactStore,
    artifact_dir: Path,
    sampled_fps: int = 5,
    max_frames: int = 30,
    output_fps: int = 24,
    timeout_seconds: float = 30.0,
) -> None:
    """Sample across full video duration, run workers concurrently, and encode playable MP4s."""
    job_t0 = time.perf_counter()
    try:
        frames, duration_s, out_fps = await asyncio.to_thread(
            extract_full_length_frames,
            video_bytes,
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
                "model_version": registry[mid].weight,
                "device": "cpu",
                "latency_ms": 0.0,
                "predictions": [],
                "best_score": -1.0,
                "preview_artifact_id": None,
                "frame_jpegs": [],
                "frames_ok": 0,
                "error": None,
            }
            for mid in selected_ids
        }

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
                        art_id = res.get("artifact_id")
                        if art_id:
                            found = artifact_store.get(art_id)
                            if found is not None:
                                slot["frame_jpegs"].append(found[0])
                        frame_score = sum(
                            float(p.get("score", 0.0))
                            for p in (res["predictions"] or [])
                            if isinstance(p, dict)
                        )
                        if slot["preview_artifact_id"] is None or frame_score > slot["best_score"]:
                            slot["best_score"] = frame_score
                            slot["preview_artifact_id"] = art_id
                            slot["predictions"] = res["predictions"]
                    else:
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
                vid_art_id = await asyncio.to_thread(
                    encode_jpegs_to_h264_mp4,
                    slot["frame_jpegs"],
                    artifact_dir,
                    mid_key,
                    out_fps,
                    float(output_fps),
                )
                total_render_s = round(time.perf_counter() - job_t0, 2)
                final_results[mid_key] = {
                    "status": "ok",
                    "model_version": slot["model_version"],
                    "device": slot["device"],
                    "latency_ms": slot["latency_ms"],
                    "predictions": slot["predictions"],
                    "artifact_id": vid_art_id or slot["preview_artifact_id"],
                    "media_type": "video/mp4" if vid_art_id else "image/jpeg",
                    "preview_artifact_id": slot["preview_artifact_id"],
                    "frames_processed": slot["frames_ok"],
                    "video_duration_s": duration_s,
                    "output_fps": output_fps if vid_art_id else out_fps,
                    "render_time_s": total_render_s,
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
                    "video_duration_s": duration_s,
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
