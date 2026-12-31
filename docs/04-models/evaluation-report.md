# Model weights, accuracy, confusion matrix & live latency report

Date: 2026-12-31  
Runtime: Docker Engine `29.10.2`, `ultralytics/ultralytics:latest-cpu` (`Ultralytics 8.4.268`, `Python 3.14.11`, `torch 2.16.0+cpu`, CPU: `13th Gen Intel Core i7-13620H`).  
Raw machine-readable output: [eval-report.json](../05-quality/evidence/eval/eval-report.json) · Reproducible script: [run_full_eval.py](../../scripts/run_full_eval.py)

## 1. Model weights & checksums (`./models/`, read-only offline mount)

| Service | Weight | Bytes | Size (MB) | Parameters | SHA-256 |
|---|---|---:|---:|---:|---|
| Detection | `yolo11n.pt` | `5,613,764` | `5.35` | `2,624,080` | `0EBBC80D4A7680D14987A577CD21342B65ECFD94632BD9A8DA63AE6417644EE1` |
| Segmentation | `yolo11n-seg.pt` | `6,182,636` | `5.90` | `2,876,848` | `55ED65C56C91713D23E8402371C6C49A6FD84F257F7DCE452E8D70E41DCBE152` |
| Pose | `yolo11n-pose.pt` | `6,255,593` | `5.97` | `2,874,462` | `869E83FCDFFDC7371FA4E34CD8E51C838CC729571D1635E5141E3075E9319DC0` |
| Classification | `yolo11n-cls.pt` | `5,790,624` | `5.52` | `2,812,104` | `C62D41BF9625777760018BF914D2E6CD472420CCD01706D97A61CB6C82502BD7` |
| OBB | `yolo11n-obb.pt` | `5,795,654` | `5.53` | `2,664,432` | `B62898EBF38940CA4DF323863E45EE9D84A1A46D5D11EBDDE529FB33AA9F3A32` |

*(Weights remain gitignored by `*.pt` and are mounted read-only at `/models` inside the air-gapped `visionmesh-internal` Docker network.)*

## 2. Measured validation accuracy (`model.val()`)

| Service | Dataset (`imgsz`) | Precision | Recall | mAP@50 | mAP@50–95 |
|---|---|---:|---:|---:|---:|
| Detection (Box) | `coco128.yaml` (`640`) | `0.6633` | `0.5894` | `0.6737` | `0.5059` |
| Segmentation (Box) | `coco128-seg.yaml` (`640`) | `0.7417` | `0.5662` | `0.6613` | `0.4917` |
| Segmentation (Mask) | `coco128-seg.yaml` (`640`) | `0.7249` | `0.5444` | `0.6232` | `0.4136` |
| Pose (Box) | `coco8-pose.yaml` (`640`) | `0.8112` | `0.9286` | `0.9141` | `0.7225` |
| Pose (Keypoint OKS) | `coco8-pose.yaml` (`640`) | `1.0000` | `0.6968` | `0.7637` | `0.3502` |
| OBB (Rotated Box) | `dota128.yaml` (`1024`) | `0.9113` | `0.9275` | `0.9542` | `0.6554` |
| Classification | *Pending subset (`BL-04`)* | `N/A` | `N/A` | `N/A` | `N/A` |

> **Dataset caveats:** `coco128` / `coco128-seg` reuse `train2017` images for `val`; `coco8-pose` contains only 8 images; `dota128` is aerial-domain imagery; Classification lacks a tiny ImageNet subset in the repo (`ImageNet.yaml` is 144 GB). Treat these as reproducible **baseline smoke metrics**, not unbiased held-out population accuracy.

## 3. Confusion matrix parameters & plots

> **Technical note:** Ultralytics computes the raw confusion matrix at very low default confidence (`conf=0.001`) to capture maximum recall. This inflates background **`FP`** relative to the optimal-F1 **Precision / Recall** reported in Section 2.

| Service | Matrix Shape | TP | FP | FN | CM Recall | Plot |
|---|---|---:|---:|---:|---:|---|
| Detection | `81 × 81` | `737` | `19,540` | `105` | `87.53%` | [detect/confusion_matrix.svg](../05-quality/evidence/eval/detect/confusion_matrix.svg) |
| Segmentation | `81 × 81` | `746` | `20,082` | `110` | `87.15%` | [segmentation/confusion_matrix.svg](../05-quality/evidence/eval/segmentation/confusion_matrix.svg) |
| Pose | `2 × 2` | `14` | `183` | `0` | `100.00%` | [pose/confusion_matrix.svg](../05-quality/evidence/eval/pose/confusion_matrix.svg) |
| OBB | `16 × 16` | `2,014` | `1,521` | `29` | `98.58%` | [obb/confusion_matrix.svg](../05-quality/evidence/eval/obb/confusion_matrix.svg) |

## 4. Live Docker benchmark comparison (`7/7 containers`, `5/5 models ready`)

Fixture: `tests/fixtures/bus.jpg` (137 KB) • CPU inside Docker Desktop (`13th Gen Intel Core i7-13620H`, `16 CPUs`, `7.63 GiB RAM`)

| ID | Scenario | Concurrency | Reqs | Errors | Throughput (req/s) | Model Inf/s | p50 | p95 | p99 | Evidence |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **`BM-001`** | 1 model (`detect`) | 1 | 10 | `0%` | **`9.04`** | `9.04` | **`97.84 ms`** | **`106.48 ms`** | `107.10 ms` | [bm-001-detect-cpu.json](../05-quality/evidence/bm-001-detect-cpu.json) |
| **`BM-002`** | 5 models **sequential** | 1 | 5 | `0%` | `~1.28` | `~6.39` | **`782.99 ms`** (avg) | — | `1105.68 ms` (max) | Measured live |
| **`BM-003`** | 5 models **parallel** | 1 | 10 | `0%` | **`3.54`** | `17.70` | **`272.78 ms`** | **`290.03 ms`** | `294.19 ms` | [bm-003-5model-parallel-1u.json](../05-quality/evidence/bm-003-5model-parallel-1u.json) |
| **`BM-004`** | 1 model burst (`>4` cap) | 5 | 15 | `73.33%` (`429`) | **`32.30`** | — | **`262.71 ms`** | **`368.59 ms`** | `378.03 ms` | [bm-004-detect-5u-cpu.json](../05-quality/evidence/bm-004-detect-5u-cpu.json) |
| **`BM-005`** | 5 models **parallel** | 4 | 12 | `0%` | **`3.89`** | **`19.45`** | **`973.62 ms`** | **`1051.45 ms`** | `1078.78 ms` | [bm-005-5model-parallel-4u.json](../05-quality/evidence/bm-005-5model-parallel-4u.json) |

- **Measured parallel speedup (`BM-002` vs `BM-003`):** `782.99 / 272.78` = **`2.87×` faster latency** with parallel fan-out.
- **CPU contention under load (`BM-003` → `BM-005`):** 4 concurrent users across 5 CPU workers (`20` concurrent inferences) keeps `0%` errors and raises total inference throughput from `17.70` to **`19.45 inf/s`**, while p50 latency increases **`3.57×`** (`272.78 ms` → `973.62 ms`).
- **Combined live RAM across all 7 containers:** **`~1.64 GiB`** / `7.63 GiB`.
