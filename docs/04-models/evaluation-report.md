# Master Model Evaluation Report — Weights, Accuracy, Confusion Matrices & Benchmarks

Date: 2026-12-31  
Runtime: Docker Engine `29.10.2`, `ultralytics/ultralytics:latest-cpu` (`Ultralytics 8.4.268`, `Python 3.14.11`, `torch 2.16.0+cpu`, CPU: `13th Gen Intel Core i7-13620H`, `16 CPUs`, `7.63 GiB RAM`).  
Live Production Family: **`YOLO26s`** (upgraded from baseline `YOLO11n`).  
Raw JSONs: [eval-report.json (YOLO11n)](../05-quality/evidence/eval/eval-report.json) · [eval-report-yolo26s.json (YOLO26s)](../05-quality/evidence/eval-yolo26s/eval-report-yolo26s.json)  
Scripts: [run_full_eval.py](../../scripts/run_full_eval.py) · [run_yolo26s_eval.py](../../scripts/run_yolo26s_eval.py) · [benchmark.py](../../scripts/benchmark.py)

---

## 1. All Model Weights, Parameter Counts & SHA-256 Checksums (`./models/`, read-only mount)

### A. Live Production Weights — `YOLO26s` (`98.58 MB` total)

| Service | Weight | Bytes | Size (MB) | Parameters | SHA-256 |
|---|---|---:|---:|---:|---|
| Detection | `yolo26s.pt` | `20,422,725` | `19.48` | `10,009,784` | `646F8BC3FE0A656803D95C294F7852321748CB29D13466A1AF8862E2DB384A1B` |
| Segmentation | `yolo26s-seg.pt` | `23,467,933` | `22.38` | `11,505,800` | `3DA1D83E31CAEC96F9300EB4064F4F62882C133C7C264D63DFE61A7C197837A4` |
| Pose | `yolo26s-pose.pt` | `24,151,790` | `23.03` | `11,809,352` | `A083ADB42303728AE14C4BD6BD56D80DA46F82FB2564DBD6F31DCC92EA321646` |
| Classification | `yolo26s-cls.pt` | `13,622,082` | `12.99` | `6,724,008` | `816790029D5DF3FEF358F03C8144B96339D8824EE25577AEDA8BE0963E5C5F09` |
| OBB | `yolo26s-obb.pt` | `21,701,632` | `20.70` | `10,531,832` | `38DBD72EF6804F9BBBEA7AD20F486E6CA6E093C8CD9BC857207A846565BD6E0B` |

### B. Baseline Weights — `YOLO11n` (`28.27 MB` total)

| Service | Weight | Bytes | Size (MB) | Parameters | SHA-256 |
|---|---|---:|---:|---:|---|
| Detection | `yolo11n.pt` | `5,613,764` | `5.35` | `2,624,080` | `0EBBC80D4A7680D14987A577CD21342B65ECFD94632BD9A8DA63AE6417644EE1` |
| Segmentation | `yolo11n-seg.pt` | `6,182,636` | `5.90` | `2,876,848` | `55ED65C56C91713D23E8402371C6C49A6FD84F257F7DCE452E8D70E41DCBE152` |
| Pose | `yolo11n-pose.pt` | `6,255,593` | `5.97` | `2,874,462` | `869E83FCDFFDC7371FA4E34CD8E51C838CC729571D1635E5141E3075E9319DC0` |
| Classification | `yolo11n-cls.pt` | `5,790,624` | `5.52` | `2,812,104` | `C62D41BF9625777760018BF914D2E6CD472420CCD01706D97A61CB6C82502BD7` |
| OBB | `yolo11n-obb.pt` | `5,795,654` | `5.53` | `2,664,432` | `B62898EBF38940CA4DF323863E45EE9D84A1A46D5D11EBDDE529FB33AA9F3A32` |

*(Weights remain gitignored by `*.pt` and are mounted read-only at `/models` inside the air-gapped `visionmesh-internal` Docker network.)*

---

## 2. Accuracy Comparison (`model.val()`): `YOLO11n` vs `YOLO26s`

| Service / Metric | Dataset (`imgsz`) | `YOLO11n` P | **`YOLO26s` P** | `YOLO11n` R | **`YOLO26s` R** | `YOLO11n` mAP@50 | **`YOLO26s` mAP@50** | `YOLO11n` mAP@50–95 | **`YOLO26s` mAP@50–95** |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Detection (Box) | `coco128.yaml` (`640`) | `0.6633` | **`0.8104`** | `0.5894` | **`0.6377`** | `0.6737` | **`0.7544`** | `0.5059` | **`0.5771`** |
| Segmentation (Box) | `coco128-seg.yaml` (`640`) | `0.7417` | **`0.7603`** | `0.5662` | **`0.6582`** | `0.6613` | **`0.7457`** | `0.4917` | **`0.5658`** |
| Segmentation (Mask) | `coco128-seg.yaml` (`640`) | `0.7249` | **`0.7662`** | `0.5444` | **`0.6231`** | `0.6232` | **`0.7113`** | `0.4136` | **`0.4924`** |
| Pose (Box) | `coco8-pose.yaml` (`640`) | `0.8112` | **`0.9866`** | `0.9286` | `0.8571` | `0.9141` | **`0.9527`** | `0.7225` | `0.7108` |
| Pose (Keypoint OKS) | `coco8-pose.yaml` (`640`) | `1.0000` | **`1.0000`** | `0.6968` | **`0.7028`** | `0.7637` | `0.7577` | `0.3502` | **`0.4834`** |
| OBB (Rotated Box) | `dota128.yaml` (`1024`) | `0.9113` | **`0.9502`** | `0.9275` | **`0.9467`** | `0.9542` | **`0.9708`** | `0.6554` | **`0.7317`** |
| Classification | *Pending subset (`BL-04`)* | `N/A` | `N/A` | `N/A` | `N/A` | `N/A` | `N/A` | `N/A` | `N/A` |

> **Key Gains from Upgrading `YOLO11n` → `YOLO26s`:**
> - **Detection:** `+14.7%` Precision, `+8.1%` mAP@50, `+7.1%` mAP@50–95
> - **Segmentation (Mask):** `+8.8%` mAP@50, `+7.9%` mAP@50–95
> - **Pose (OKS):** `+17.5%` Box Precision, **`+13.3%` Keypoint OKS mAP@50–95**
> - **OBB:** `+3.9%` Precision, `+7.6%` mAP@50–95 (and eliminated the `bus.jpg` street false positive!)

> **Dataset caveats:** `coco128` / `coco128-seg` reuse `train2017` images for `val`; `coco8-pose` contains only 8 images; `dota128` is aerial-domain imagery; Classification lacks a tiny ImageNet subset in the repo (`ImageNet.yaml` is 144 GB). Treat these as reproducible **baseline smoke metrics**, not unbiased held-out population scores.

---

## 3. Confusion Matrix Parameters & Saved SVG Plots

> **Technical note:** Ultralytics computes the raw confusion matrix at very low default confidence (`conf=0.001`) to capture maximum recall. This inflates background **`FP`** relative to the optimal-F1 **Precision / Recall** reported in Section 2.

### A. `YOLO26s` (Live Production)

| Service | Matrix Shape | TP | FP | FN | CM Recall | CM Precision | CM F1 | Plot |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Detection | `81 × 81` | `804` | `14,300` | `77` | `91.26%` | `0.0532` | `0.1005` | [detect/confusion_matrix.svg](../05-quality/evidence/eval-yolo26s/detect/confusion_matrix.svg) |
| Segmentation | `81 × 81` | `800` | `14,041` | `80` | `90.91%` | `0.0539` | `0.1018` | [segmentation/confusion_matrix.svg](../05-quality/evidence/eval-yolo26s/segmentation/confusion_matrix.svg) |
| Pose | `2 × 2` | `14` | `127` | `0` | `100.00%` | `0.0993` | `0.1807` | [pose/confusion_matrix.svg](../05-quality/evidence/eval-yolo26s/pose/confusion_matrix.svg) |
| OBB | `16 × 16` | `2,034` | `755` | `20` | `99.03%` | `0.7293` | `0.8400` | [obb/confusion_matrix.svg](../05-quality/evidence/eval-yolo26s/obb/confusion_matrix.svg) |

### B. `YOLO11n` (Baseline)

| Service | Matrix Shape | TP | FP | FN | CM Recall | CM Precision | CM F1 | Plot |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Detection | `81 × 81` | `737` | `19,540` | `105` | `87.53%` | `0.0363` | `0.0697` | [detect/confusion_matrix.svg](../05-quality/evidence/eval/detect/confusion_matrix.svg) |
| Segmentation | `81 × 81` | `746` | `20,082` | `110` | `87.15%` | `0.0358` | `0.0688` | [segmentation/confusion_matrix.svg](../05-quality/evidence/eval/segmentation/confusion_matrix.svg) |
| Pose | `2 × 2` | `14` | `183` | `0` | `100.00%` | `0.0711` | `0.1328` | [pose/confusion_matrix.svg](../05-quality/evidence/eval/pose/confusion_matrix.svg) |
| OBB | `16 × 16` | `2,014` | `1,521` | `29` | `98.58%` | `0.5697` | `0.7221` | [obb/confusion_matrix.svg](../05-quality/evidence/eval/obb/confusion_matrix.svg) |

---

## 4. Live Docker Benchmarks (`7/7 containers`, `5/5 models ready`)

Fixture: `tests/fixtures/bus.jpg` (137 KB) • CPU inside Docker Desktop

| ID | Family | Scenario | Users | Reqs | Errors | Throughput (req/s) | p50 | p95 | p99 | Evidence |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| **`BM-001`** | `YOLO11n` | 1 model (`detect`) | 1 | 10 | `0%` | `9.04` | `97.84 ms` | `106.48 ms` | `107.10 ms` | [bm-001-detect-cpu.json](../05-quality/evidence/bm-001-detect-cpu.json) |
| **`BM-002`** | `YOLO11n` | 5 models **sequential** | 1 | 5 | `0%` | `~1.28` | `782.99 ms` (avg) | — | `1105.68 ms` | Measured live |
| **`BM-003`** | `YOLO11n` | 5 models **parallel** | 1 | 10 | `0%` | `3.54` | `272.78 ms` | `290.03 ms` | `294.19 ms` | [bm-003-5model-parallel-1u.json](../05-quality/evidence/bm-003-5model-parallel-1u.json) |
| **`BM-003`** | **`YOLO26s`** | 5 models **parallel** | 1 | 10 | `0%` | **`1.29`** | **`706.10 ms`** | **`1006.95 ms`** | `1113.24 ms` | [bm-003-yolo26s-5model-parallel.json](../05-quality/evidence/bm-003-yolo26s-5model-parallel.json) |
| **`BM-004`** | `YOLO11n` | 1 model burst (`>4` cap) | 5 | 15 | `73.33%` (`429`) | `32.30` | `262.71 ms` | `368.59 ms` | `378.03 ms` | [bm-004-detect-5u-cpu.json](../05-quality/evidence/bm-004-detect-5u-cpu.json) |
| **`BM-005`** | `YOLO11n` | 5 models **parallel** | 4 | 12 | `0%` | `3.89` (`19.45` inf/s) | `973.62 ms` | `1051.45 ms` | `1078.78 ms` | [bm-005-5model-parallel-4u.json](../05-quality/evidence/bm-005-5model-parallel-4u.json) |

- **Parallel speedup (`YOLO11n`):** `782.99 / 272.78` = **`2.87×` faster**.
- **Quality vs Speed trade-off (`YOLO11n` → `YOLO26s`):** `+7%–15%` accuracy gain & `~30%–50%` fewer false positives at `2.59×` CPU latency (`272.78 ms` → `706.10 ms` p50 across all 5 parallel tasks).
