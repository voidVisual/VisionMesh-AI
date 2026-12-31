# Model services and evaluation plan

Baseline is five independent task services. Exact family, weights and licensing require approval and a feasibility test.

| Service | PRD weight | Output | Candidate full dataset / metric | Verified lightweight starter YAML (local Ultralytics) |
|---|---|---|---|---|
| Detection | yolo11n.pt | Boxes, classes, scores | COCO `coco.yaml` (20.3 GB) / box mAP50–95; P/R | `coco128.yaml` (128 imgs, **7 MB**) / `coco8.yaml` |
| Segmentation | yolo11n-seg.pt | Instance masks and boxes | COCO / mask mAP50–95 | `coco128-seg.yaml` (128 imgs, **7 MB**) / `coco8-seg.yaml` |
| Pose | yolo11n-pose.pt | Person boxes, keypoints and skeleton | COCO Keypoints `coco-pose.yaml` (20.2 GB) / OKS mAP | `coco8-pose.yaml` (8 imgs, 17 kpts, **1 MB**) |
| Classification | yolo11n-cls.pt | Ranked classes/scores | ImageNet `ImageNet.yaml` (144 GB) / top-1/top-5 | None in repo; need small ImageNet-compatible subset (200 imgs) |
| OBB | yolo11n-obb.pt | Rotated boxes, classes and scores | DOTA `DOTAv1.yaml` (2 GB) / rotated-box mAP | `dota128.yaml` (128 aerial imgs, **34 MB**) / `dota8.yaml` |

## Local Ultralytics repository findings (verified 2026-12-31)

Inspected `C:\Users\omgho\OneDrive\Desktop\ultralytics`:
- **Model families present:** Both **YOLO11** (`yolo11.yaml`, `yolo11-seg.yaml`, `yolo11-pose.yaml`, `yolo11-cls.yaml`, `yolo11-obb.yaml`) and **YOLO26** (`yolo26.yaml`, `yolo26-seg.yaml`, `yolo26-pose.yaml`, `yolo26-cls.yaml`, `yolo26-obb.yaml`) exist for all five tasks. Bonus future configs present: `yolo26-depth.yaml`, `yolo26-sem.yaml`, `yoloe-11*.yaml`, `yoloe-26*.yaml`.
- **Weights status:** No pre-downloaded `.pt`/`.onnx` weights were verified; weights must still be downloaded and SHA-256 pinned in Sprint 1 (`VM-002`, `VM-003`).
- **Starter datasets caveat:** `coco128.yaml`, `coco128-seg.yaml`, `coco8-pose.yaml`, and `dota128.yaml` total **~49 MB** and provide exact class maps, keypoint names (`kpt_names`), and GitHub release URLs for fast smoke/baseline runs. However, `coco128` reuses `train2017` for both `train` and `val`, so it is **not** an unbiased generalization benchmark.
- **Smoke-test assets on disk:** `ultralytics/assets/bus.jpg` (137 KB) and `ultralytics/assets/zidane.jpg` (50 KB).
- **Alternative CPU inference backends:** `examples/python/ONNXRuntime/` and `examples/python/OpenCV-DNN/` (with shared `examples/python/common/` pre/post-processing) support all five tasks via `yolo export format=onnx opset=12` — candidate for lighter CPU containers and `BM-014`.
- **High-resolution OBB option (future):** `examples/python/High-Resolution-Tiling/` supports tiled inference on large aerial imagery.
- **License confirmed locally:** `pyproject.toml` declares `AGPL-3.0` and `requires-python >= 3.8` (supports Python 3.11).

Ultralytics documents YOLO11 across the five tasks and lists YOLO26 as newest: https://docs.ultralytics.com/models. Keep YOLO11 as the baseline proposal pending comparison (`BL-09`). OBB on DOTA is aerial-domain evidence, not a general-photo claim.

## Service lifecycle

Pin runtime/package/weight checksum; load once at startup; warm up; report readiness only after weight load; decode and preprocess once; run bounded inference; map to task schema; render artifact; return timings/version/device; shut down within a bound.

## Evaluation protocol

For each task record dataset version, URL, access date, license, sample IDs, labels, split, preprocessing, weight checksum, software versions, device and exact configuration. Keep evaluation separate from training/tuning. Report per-class support and errors. PRD sample counts of 100 per four tasks and 200 for classification are starter baselines, not broad statistical claims.

Metrics: detection box mAP50–95 and precision/recall; segmentation mask mAP50–95; pose OKS mAP; classification top-1/top-5; OBB rotated-box mAP. Keep predictive quality separate from system latency and throughput. Compare variants on same data, device, preprocessing and warm-up.

## Data and licensing gate

Ultralytics says YOLO11 and its package are available under AGPL-3.0 and that closed-source product use needs an Enterprise License unless a separate applicable agreement grants rights: https://docs.ultralytics.com/. Resolve before redistribution or hosted use.

COCO covers detection, segmentation and person keypoints: https://cocodataset.org/. DOTA provides oriented aerial annotations: https://captain-whu.github.io/DOTA/. Classification requires its own approved data. Verify exact artifact terms; availability does not imply redistribution permission.

Required artifacts: model card, dataset manifest, evaluation config/command, machine-readable summary, human-readable report, checksum/version record and smoke evidence.
