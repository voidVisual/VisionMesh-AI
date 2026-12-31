"""Reproducible evaluation harness for VisionMesh AI (Sprint 7 / VM-021).

Runs Ultralytics validation on an approved dataset YAML and writes a machine-readable
JSON summary including software versions, weight SHA-256, and device metadata.
Never fabricates metrics when weights or packages are missing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import time
from pathlib import Path
from typing import Any, Dict


TASK_DEFAULTS: Dict[str, Dict[str, Any]] = {
    "detect": {"weight": "yolo11n.pt", "data": "coco128.yaml", "imgsz": 640},
    "segmentation": {"weight": "yolo11n-seg.pt", "data": "coco128-seg.yaml", "imgsz": 640},
    "pose": {"weight": "yolo11n-pose.pt", "data": "coco8-pose.yaml", "imgsz": 640},
    "classification": {"weight": "yolo11n-cls.pt", "data": "ImageNet.yaml", "imgsz": 224},
    "obb": {"weight": "yolo11n-obb.pt", "data": "dota128.yaml", "imgsz": 1024},
}


def sha256_file(path: Path) -> str:
    if not path.exists():
        return "not-local"
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_eval(task: str, weight: str, data: str, imgsz: int, device: str, out_path: Path) -> Dict[str, Any]:
    from ultralytics import YOLO  # Fail explicitly if ultralytics is not installed

    model = YOLO(weight)
    t0 = time.perf_counter()
    metrics = model.val(data=data, imgsz=imgsz, device=device, verbose=False)
    elapsed_s = round(time.perf_counter() - t0, 2)

    summary: Dict[str, Any] = {
        "task": task,
        "weight": weight,
        "weight_sha256": sha256_file(Path(weight)),
        "dataset_yaml": data,
        "imgsz": imgsz,
        "device": device,
        "python": platform.python_version(),
        "elapsed_seconds": elapsed_s,
        "results_dict": getattr(metrics, "results_dict", {}),
        "note": "Record dataset license and train/val split caveats alongside this summary.",
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate a VisionMesh AI model task.")
    parser.add_argument("--task", choices=sorted(TASK_DEFAULTS.keys()), required=True)
    parser.add_argument("--weight", default=None)
    parser.add_argument("--data", default=None)
    parser.add_argument("--imgsz", type=int, default=None)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--out", default="docs/05-quality/evidence/eval-summary.json")
    args = parser.parse_args()

    defaults = TASK_DEFAULTS[args.task]
    summary = run_eval(
        task=args.task,
        weight=args.weight or defaults["weight"],
        data=args.data or defaults["data"],
        imgsz=args.imgsz or defaults["imgsz"],
        device=args.device,
        out_path=Path(args.out),
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
