# Dataset manifests (Sprint 7 / v0.7.0)

Status: **Starter manifests prepared** from verified local repository `C:\Users\omgho\OneDrive\Desktop\ultralytics\ultralytics\cfg\datasets\`.  
No raw datasets are committed to Git. No model accuracy scores have been recorded yet (`ultralytics` not installed in local environment).

| Task | Weight (PRD) | Starter YAML | Approx Size | Full YAML | Primary Metric | Caveat |
|---|---|---|---|---|---|---|
| `detect` | `yolo11n.pt` | `coco128.yaml` | 7 MB | `coco.yaml` (20.3 GB) | box mAP50–95, P/R | Reuses `train2017` for val — smoke/baseline only |
| `segmentation` | `yolo11n-seg.pt` | `coco128-seg.yaml` | 7 MB | COCO masks | mask mAP50–95 | Same overlap caveat as `coco128` |
| `pose` | `yolo11n-pose.pt` | `coco8-pose.yaml` | 1 MB | `coco-pose.yaml` (20.2 GB) | OKS mAP | 8 imgs only (17 COCO keypoints) |
| `classification` | `yolo11n-cls.pt` | *Pending subset* | — | `ImageNet.yaml` (144 GB) | Top-1 / Top-5 | Needs approved 200-image ImageNet-compatible subset |
| `obb` | `yolo11n-obb.pt` | `dota128.yaml` | 34 MB | `DOTAv1.yaml` (2 GB) | rotated-box mAP | Aerial imagery only; not general-photo claim |

## Committed Smoke Fixtures

| File | Source | Size | Purpose |
|---|---|---|---|
| `tests/fixtures/bus.jpg` | `ultralytics/assets/bus.jpg` | 137,419 B | Detection, segmentation, pose, classification smoke & validation tests |
| `tests/fixtures/zidane.jpg` | `ultralytics/assets/zidane.jpg` | 50,427 B | Pose & detection smoke, truncation error tests |

## Download URLs (from local Ultralytics YAMLs)

- `coco128`: `https://github.com/ultralytics/assets/releases/download/v0.0.0/coco128.zip`
- `coco8-pose`: `https://github.com/ultralytics/assets/releases/download/v0.0.0/coco8-pose.zip`
- `dota128`: `https://github.com/ultralytics/assets/releases/download/v0.0.0/dota128.zip`

Re-verify dataset licenses and redistribution terms before sharing artifacts externally (`BL-04`).
