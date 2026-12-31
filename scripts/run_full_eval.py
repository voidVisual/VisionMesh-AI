from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, Dict

import numpy as np
from ultralytics import YOLO

OUT_DIR = Path("/out")
OUT_DIR.mkdir(parents=True, exist_ok=True)

TASKS = [
    ("detect", "/models/yolo11n.pt", "coco128.yaml", 640),
    ("segmentation", "/models/yolo11n-seg.pt", "coco128-seg.yaml", 640),
    ("pose", "/models/yolo11n-pose.pt", "coco8-pose.yaml", 640),
    ("obb", "/models/yolo11n-obb.pt", "dota128.yaml", 1024),
]

report: Dict[str, Any] = {"models": {}}

# Also collect exact parameter count for classification (no tiny ImageNet subset available)
cls_model = YOLO("/models/yolo11n-cls.pt")
report["models"]["classification"] = {
    "weight": "yolo11n-cls.pt",
    "params": int(sum(p.numel() for p in cls_model.model.parameters())),
    "evaluated": False,
    "reason": "No small ImageNet-compatible subset in repo (full ImageNet.yaml is 144 GB; BL-04).",
}

for task, weight_path, data_yaml, imgsz in TASKS:
    print(f"=== Evaluating {task}: {weight_path} on {data_yaml} ===", flush=True)
    model = YOLO(weight_path)
    params = int(sum(p.numel() for p in model.model.parameters()))
    metrics = model.val(
        data=data_yaml,
        imgsz=imgsz,
        device="cpu",
        plots=True,
        verbose=False,
        project=str(OUT_DIR),
        name=task,
        exist_ok=True,
    )
    entry: Dict[str, Any] = {
        "weight": Path(weight_path).name,
        "dataset": data_yaml,
        "imgsz": imgsz,
        "params": params,
        "evaluated": True,
        "results_dict": {k: round(float(v), 4) for k, v in metrics.results_dict.items()},
    }
    cm = getattr(metrics, "confusion_matrix", None)
    if cm is not None and hasattr(cm, "matrix") and cm.matrix is not None:
        mat = np.asarray(cm.matrix, dtype=float)
        # Last row/col is background class in Ultralytics confusion matrix
        n_cls = mat.shape[0] - 1
        tp = float(np.trace(mat[:n_cls, :n_cls]))
        # Column = GT, Row = Pred in Ultralytics Detection/OBB CM
        fp = float(mat[:n_cls, n_cls].sum()) + float(mat[:n_cls, :n_cls].sum() - tp)
        fn = float(mat[n_cls, :n_cls].sum())
        cm_prec = round(tp / (tp + fp), 4) if (tp + fp) > 0 else 0.0
        cm_rec = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 0.0
        cm_f1 = round(2 * cm_prec * cm_rec / (cm_prec + cm_rec), 4) if (cm_prec + cm_rec) > 0 else 0.0
        entry["confusion_matrix"] = {
            "matrix_shape": list(mat.shape),
            "tp": int(round(tp)),
            "fp": int(round(fp)),
            "fn": int(round(fn)),
            "precision_from_cm": cm_prec,
            "recall_from_cm": cm_rec,
            "f1_from_cm": cm_f1,
            "plot_file": f"docs/05-quality/evidence/eval/{task}/confusion_matrix.png",
        }
    report["models"][task] = entry

(OUT_DIR / "eval-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("=== ALL DONE ===", flush=True)
print(json.dumps(report, indent=2), flush=True)
