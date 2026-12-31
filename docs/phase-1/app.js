/* VisionMesh AI — Phase 1 Interactive Documentation Portal Logic */

const ARCH_NODES = {
  browser: {
    title: "Browser Client",
    badge: "ACTOR",
    badgeClass: "",
    role: "Vision User, Evaluator, or Operator interacting via desktop/mobile web browser.",
    exposure: "External to Compose (user machine)",
    stack: "Modern browser (Brave / Chrome / Edge / Firefox)",
    ports: "Connects to localhost:3000 & localhost:8000",
    links: "FR-001–FR-009, FR-022–FR-027",
    notes: "No authentication in local demo baseline (BL-01, BL-07). Public hosting requires auth & threat model first."
  },
  frontend: {
    title: "Frontend UI Container",
    badge: "HOST :3000",
    badgeClass: "b",
    role: "Upload & validation preview, model selector (1..5), run trigger, side-by-side comparison, per-model latency/health, raw JSON inspector.",
    exposure: "Host loopback localhost:3000",
    stack: "Next.js, TypeScript, Tailwind CSS, shadcn/ui, TanStack Query (proposed)",
    ports: "Host 3000 → Container 3000",
    links: "FR-005, FR-006–009, FR-022–027, FR-030–035",
    notes: "Must provide keyboard-accessible controls, explicit empty-result states, and clear degraded/partial error banners."
  },
  gateway: {
    title: "Central API Gateway",
    badge: "HOST :8000",
    badgeClass: "b",
    role: "Single entry point. Validates media & model IDs, deduplicates selections, manages 4 in-flight cap, dispatches concurrent HTTPX fan-out with deadlines, runs bounded async video jobs, aggregates partial results, serves opaque artifacts.",
    exposure: "Host loopback localhost:8000",
    stack: "Python 3.11, FastAPI, Uvicorn, HTTPX, asyncio, Pydantic (proposed)",
    ports: "Host 8000 → Container 8000",
    links: "FR-018–021, FR-028–029, NFR-003–006, NFR-013",
    notes: "/health/ready stays 200 even if one model service is down. Returns safe error messages with no stack traces or host paths."
  },
  detect: {
    title: "Detection Service",
    badge: "PRIVATE :8000",
    badgeClass: "g",
    role: "Owns yolo11n.pt lifecycle, preprocessing, inference, postprocessing, and annotated box rendering.",
    exposure: "Private Docker network only (no host port)",
    stack: "FastAPI, Ultralytics YOLO11, PyTorch, OpenCV/Pillow, NumPy",
    ports: "internal:8000 (DNS: detect)",
    links: "FR-010, FR-015–017, FR-022",
    notes: "Proposed imgsz=640. Evaluated on COCO box mAP50–95 (100 starter images)."
  },
  seg: {
    title: "Instance Segmentation Service",
    badge: "PRIVATE :8000",
    badgeClass: "g",
    role: "Owns yolo11n-seg.pt lifecycle and outputs instance masks, bounding boxes, labels, scores, and annotated image/video.",
    exposure: "Private Docker network only (no host port)",
    stack: "FastAPI, Ultralytics YOLO11, PyTorch, OpenCV/Pillow, NumPy",
    ports: "internal:8000 (DNS: segmentation)",
    links: "FR-011, FR-015–017, FR-022",
    notes: "Proposed imgsz=640. Evaluated on COCO mask mAP50–95 (100 starter images)."
  },
  pose: {
    title: "Pose Estimation Service",
    badge: "PRIVATE :8000",
    badgeClass: "g",
    role: "Owns yolo11n-pose.pt lifecycle and outputs person boxes, keypoints, skeleton links, and annotated output.",
    exposure: "Private Docker network only (no host port)",
    stack: "FastAPI, Ultralytics YOLO11, PyTorch, OpenCV/Pillow, NumPy",
    ports: "internal:8000 (DNS: pose)",
    links: "FR-012, FR-015–017, FR-022",
    notes: "Proposed imgsz=640. Evaluated on COCO Keypoints OKS mAP (100 starter images)."
  },
  cls: {
    title: "Classification Service",
    badge: "PRIVATE :8000",
    badgeClass: "g",
    role: "Owns yolo11n-cls.pt lifecycle and outputs ranked class predictions and confidence scores.",
    exposure: "Private Docker network only (no host port)",
    stack: "FastAPI, Ultralytics YOLO11, PyTorch, Pillow, NumPy",
    ports: "internal:8000 (DNS: classification)",
    links: "FR-013, FR-015–017, FR-022",
    notes: "Proposed imgsz=224. Evaluated on ImageNet-compatible subset Top-1 / Top-5 (200 starter images)."
  },
  obb: {
    title: "Oriented Detection (OBB) Service",
    badge: "PRIVATE :8000",
    badgeClass: "g",
    role: "Owns yolo11n-obb.pt lifecycle and outputs rotated bounding boxes (4-corner polygons / angle), classes, scores, and rotated visualization.",
    exposure: "Private Docker network only (no host port)",
    stack: "FastAPI, Ultralytics YOLO11, PyTorch, OpenCV/Pillow, NumPy",
    ports: "internal:8000 (DNS: obb)",
    links: "FR-014, FR-015–017, FR-022",
    notes: "Proposed imgsz=1024. Specialized for aerial imagery (DOTA); may return empty predictions on ordinary photos."
  },
  sqlite: {
    title: "SQLite Job Metadata",
    badge: "PERSISTENCE",
    badgeClass: "",
    role: "Stores async video job records, status transitions (QUEUED/RUNNING/COMPLETED/PARTIAL/FAILED), progress counts, and timestamps.",
    exposure: "Mounted inside gateway container",
    stack: "SQLite on Docker volume",
    ports: "File-backed local DB",
    links: "FR-002, FR-033, NFR-006",
    notes: "On gateway restart, any interrupted QUEUED/RUNNING job is explicitly marked FAILED."
  },
  artifacts: {
    title: "Shared Artifact Volume",
    badge: "1H TTL",
    badgeClass: "b",
    role: "Stores uploaded temp media and annotated image/video outputs scoped by opaque request_id / artifact_id.",
    exposure: "Docker named volume (no direct public static root)",
    stack: "Docker Volume + path-contained FastAPI streaming",
    ports: "Served via GET /api/v1/artifacts/{id}",
    links: "FR-022, FR-023, FR-032, NFR-013",
    notes: "Cleanup job deletes expired artifacts after proposed 1-hour retention window."
  },
  monitoring: {
    title: "Prometheus / Grafana (Optional)",
    badge: "OPTIONAL PROFILE",
    badgeClass: "",
    role: "Optional two-container Compose profile scraping /metrics for latency histograms, throughput, and error rates.",
    exposure: "Profile-gated (not required for core 7 containers)",
    stack: "Prometheus + Grafana",
    ports: "Scrapes /metrics endpoints",
    links: "NFR-010, NFR-011",
    notes: "Keep optional unless Sprint 1 approves observability as P0."
  }
};

const FLOWS = {
  image: {
    summary: "UF-01 • Synchronous Image Inference: 1 HTTP request from UI triggers parallel HTTPX fan-out to selected model workers.",
    steps: [
      { num: "01", title: "Upload & Select", actor: "Vision User → UI", status: "b", desc: "User drops JPEG/PNG/WebP and selects 1–5 models (duplicates removed client-side & server-side)." },
      { num: "02", title: "Validate Media", actor: "Gateway", status: "b", desc: "Checks byte limit (10 MB), magic bytes, actual decode integrity & pixel cap. Rejects 413/415/422 before calling models." },
      { num: "03", title: "Registry Check", actor: "Gateway", status: "b", desc: "Validates requested model IDs against registry; rejects empty/unknown IDs with 400 and enforces 4 in-flight cap (429)." },
      { num: "04", title: "Parallel Fan-Out", actor: "Gateway → Workers", status: "b", desc: "asyncio + HTTPX dispatch POST /infer simultaneously to every selected worker with a 30s per-service deadline." },
      { num: "05", title: "Independent Infer", actor: "Model Services", status: "g", desc: "Each service preprocesses once, runs bounded inference, maps to task schema, and writes annotated output to volume." },
      { num: "06", title: "Aggregate & Render", actor: "Gateway → UI", status: "g", desc: "Returns HTTP 200 unified envelope with request_id, total_latency_ms, per-model status, timings, artifact refs & JSON." }
    ]
  },
  video: {
    summary: "UF-02 • Asynchronous Short-Video Job: returns HTTP 202 immediately so long video decoding never blocks request lifetime.",
    steps: [
      { num: "01", title: "Upload MP4", actor: "Vision User → UI", status: "b", desc: "User uploads short MP4 (proposed max 50 MB / 15s / 1080p) and selects target model tasks." },
      { num: "02", title: "Probe & Validate", actor: "Gateway + FFmpeg", status: "b", desc: "Checks codec, duration, resolution, size. Rejects invalid/oversized files with 413/415/422." },
      { num: "03", title: "Create Job (202)", actor: "Gateway → SQLite", status: "b", desc: "Persists job record (QUEUED), checks 1 active video job limit, returns HTTP 202 with opaque job_id." },
      { num: "04", title: "Poll Status", actor: "UI → Gateway", status: "b", desc: "Frontend polls GET /api/v1/jobs/{id} for state (QUEUED/RUNNING/COMPLETED/PARTIAL/FAILED) and processed frame count." },
      { num: "05", title: "Sample & Infer", actor: "Job Runner → Workers", status: "b", desc: "Extracts bounded frames (initial 5 FPS), dispatches frames to selected models, encodes playable annotated MP4s." },
      { num: "06", title: "Fetch Results", actor: "UI → Gateway", status: "g", desc: "Calls GET /api/v1/jobs/{id}/results and streams playable videos from GET /api/v1/artifacts/{id}." }
    ]
  },
  failure: {
    summary: "UF-03 • Partial Failure & Timeout Isolation: one slow/crashed model must NOT discard surviving sibling results.",
    steps: [
      { num: "01", title: "5 Models Selected", actor: "Vision User → GW", status: "b", desc: "User runs detect, segmentation, pose, classification, and obb on a valid image." },
      { num: "02", title: "Parallel Dispatch", actor: "Gateway → 5 Workers", status: "b", desc: "All 5 HTTPX POST /infer calls start concurrently with 30s independent deadlines." },
      { num: "03", title: "4 Workers Succeed", actor: "Detect/Seg/Pose/Cls", status: "g", desc: "Four services complete inference, write artifacts, and return status: 'ok' with task predictions." },
      { num: "04", title: "OBB Times Out", actor: "OBB Service", status: "r", desc: "OBB exceeds 30s deadline (or container is stopped). No automatic retry is performed." },
      { num: "05", title: "Envelope Built", actor: "Gateway", status: "r", desc: "Gateway preserves 4 successful outputs and records safe error {code: 'TIMEOUT', retryable: true} under results.obb." },
      { num: "06", title: "Degraded UI State", actor: "UI", status: "g", desc: "HTTP 200 returned with status: 'partial'. UI displays 4 visual outputs + clear OBB error badge and allows retry." }
    ]
  },
  operator: {
    summary: "UF-04 • Operator Health & Service Isolation: verify readiness probes and confirm stopping one worker preserves others.",
    steps: [
      { num: "01", title: "Check Live/Ready", actor: "Operator → GW", status: "g", desc: "Calls GET /health/live and /health/ready. Gateway stays READY independent of individual model status." },
      { num: "02", title: "Inspect Registry", actor: "Operator → GW", status: "b", desc: "Calls GET /api/v1/models and /api/v1/models/health to view versions, devices, and per-service readiness." },
      { num: "03", title: "Stop One Worker", actor: "Operator → Docker", status: "r", desc: "Stops e.g. segmentation container (docker compose stop segmentation) to simulate failure." },
      { num: "04", title: "Health Updates", actor: "Gateway", status: "r", desc: "/api/v1/models/health reports segmentation = unavailable; remaining 4 services remain ready." },
      { num: "05", title: "Run Inference", actor: "Operator → GW", status: "g", desc: "Submits test image across models; surviving 4 services return valid annotated results without gateway crash." },
      { num: "06", title: "Restore Service", actor: "Operator → Docker", status: "g", desc: "Restarts worker; service loads weights, warms up, and flips /health/ready back to 200 OK." }
    ]
  }
};

const USE_CASES = {
  "UC-01": { title: "Upload & Validate Media", actors: "Vision User", pri: "P0", links: "FR-001–004, NFR-013", desc: "Accept valid JPEG/PNG/WebP images and MP4 short videos. Reject unsupported format (415), oversized payload (413), and corrupt/undecodable media (422)." },
  "UC-02": { title: "Select Models (1..5)", actors: "Vision User", pri: "P0", links: "FR-006–009", desc: "Select a single model or multiple models. Deduplicate IDs so each selected service runs once. Reject empty or unknown selections with 400." },
  "UC-03": { title: "Run Image Inference", actors: "Vision User", pri: "P0", links: "FR-010–021", desc: "Trigger synchronous image inference via central gateway, dispatching selected models in parallel and returning one unified response envelope." },
  "UC-04": { title: "Compare Visuals & JSON", actors: "Vision User, Evaluator", pri: "P0", links: "FR-022–027", desc: "Inspect annotated images/videos side-by-side or in tabs alongside per-service elapsed latency, health status, and complete lossless raw JSON." },
  "UC-05": { title: "Inspect Eval & Benchmarks", actors: "Evaluator", pri: "P0", links: "NFR-005, NFR-014, NFR-016", desc: "Review five reproducible labeled evaluation reports, concurrent benchmark matrix (BM-001–014), and at least three documented failure/bottleneck analyses." },
  "UC-06": { title: "Submit Short-Video Job", actors: "Vision User, Evaluator", pri: "P0 (BL-06)", links: "FR-002, FR-023, FR-033", desc: "Submit bounded MP4 to async queue (HTTP 202), poll job progress and frame counts, and retrieve playable annotated outputs." },
  "UC-07": { title: "Isolate Model Failure", actors: "Operator, System", pri: "P0", links: "FR-028–029, NFR-003", desc: "Apply bounded deadlines per worker. Ensure crash/timeout/unavailable model produces structured safe error without discarding successful sibling results." },
  "UC-08": { title: "Monitor Health & Metadata", actors: "Operator", pri: "P0/P1", links: "FR-026, FR-035, NFR-011", desc: "Inspect gateway liveness/readiness independently from individual model readiness, plus task metadata, weight version, and device." },
  "UC-09": { title: "Clean Compose Deploy", actors: "Evaluator, Operator", pri: "P0", links: "NFR-007, NFR-015", desc: "Launch all seven core containers from a clean checkout using one documented command: docker compose up --build -d." },
  "UC-10": { title: "Update Service Independently", actors: "Operator", pri: "P0", links: "NFR-001, NFR-002, NFR-012", desc: "Swap model weights, thresholds, or preprocessing inside one container without coupling or modifying sibling services." }
};

const API_ENDPOINTS = [
  { group: "Gateway Public API (:8000)", method: "GET", path: "/health/live", links: "NFR-011", desc: "Gateway process liveness probe. Returns 200 if HTTP server is alive.", req: "None", curl: "curl http://localhost:8000/health/live", res: `{\n  "status": "live",\n  "service": "gateway",\n  "timestamp": "2026-12-31T06:00:00Z"\n}` },
  { group: "Gateway Public API (:8000)", method: "GET", path: "/health/ready", links: "NFR-011", desc: "Gateway readiness probe. Independent of individual model service failure (stays 200 when gateway can route & serve).", req: "None", curl: "curl http://localhost:8000/health/ready", res: `{\n  "status": "ready",\n  "registry_loaded": true,\n  "db_connected": true\n}` },
  { group: "Gateway Public API (:8000)", method: "GET", path: "/api/v1/models", links: "FR-019, FR-035", desc: "Returns model registry, supported tasks, proposed input sizes, and capabilities.", req: "None", curl: "curl http://localhost:8000/api/v1/models", res: `{\n  "models": [\n    { "id": "detect", "task": "detection", "weight": "yolo11n.pt", "imgsz": 640 },\n    { "id": "segmentation", "task": "instance_segmentation", "weight": "yolo11n-seg.pt", "imgsz": 640 },\n    { "id": "pose", "task": "pose_estimation", "weight": "yolo11n-pose.pt", "imgsz": 640 },\n    { "id": "classification", "task": "classification", "weight": "yolo11n-cls.pt", "imgsz": 224 },\n    { "id": "obb", "task": "oriented_detection", "weight": "yolo11n-obb.pt", "imgsz": 1024 }\n  ]\n}` },
  { group: "Gateway Public API (:8000)", method: "GET", path: "/api/v1/models/health", links: "FR-026, NFR-011", desc: "Polls and reports per-model readiness and availability across the 5 internal services.", req: "None", curl: "curl http://localhost:8000/api/v1/models/health", res: `{\n  "models": {\n    "detect": { "ready": true, "latency_ms": 4.2 },\n    "segmentation": { "ready": true, "latency_ms": 5.1 },\n    "pose": { "ready": true, "latency_ms": 4.8 },\n    "classification": { "ready": true, "latency_ms": 3.4 },\n    "obb": { "ready": false, "error": "UNAVAILABLE" }\n  }\n}` },
  { group: "Gateway Public API (:8000)", method: "POST", path: "/api/v1/inference/image", links: "FR-001, FR-006–021, FR-028–029", desc: "Multipart image upload + selected model IDs. Runs concurrent fan-out and returns unified response envelope (200 ok/partial).", req: "multipart/form-data:\n- file: JPEG | PNG | WebP (<=10 MB)\n- models: comma-separated or repeated IDs\n- confidence (P1 optional): float 0..1", curl: `curl -X POST http://localhost:8000/api/v1/inference/image \\\n  -F "file=@sample.jpg" \\\n  -F "models=detect,segmentation,pose"`, res: `{\n  "request_id": "req_9f3c2a1b",\n  "status": "ok",\n  "media_type": "image/jpeg",\n  "total_latency_ms": 184.6,\n  "results": { "...": "see Unified Response Envelope below" }\n}` },
  { group: "Gateway Public API (:8000)", method: "POST", path: "/api/v1/inference/video", links: "FR-002, FR-023", desc: "Validates bounded short MP4 and accepts async job. Returns HTTP 202 with opaque job_id.", req: "multipart/form-data:\n- file: MP4 (<=50 MB, <=15s, <=1080p)\n- models: selected model IDs", curl: `curl -X POST http://localhost:8000/api/v1/inference/video \\\n  -F "file=@clip.mp4" \\\n  -F "models=detect,pose"`, res: `// HTTP 202 Accepted\n{\n  "job_id": "job_4e8d1c7a",\n  "status": "QUEUED",\n  "sampled_fps": 5,\n  "poll_url": "/api/v1/jobs/job_4e8d1c7a"\n}` },
  { group: "Gateway Public API (:8000)", method: "GET", path: "/api/v1/jobs/{id}", links: "FR-033", desc: "Polls video job state, progress percentage, and processed frame count.", req: "Path param: opaque job_id", curl: "curl http://localhost:8000/api/v1/jobs/job_4e8d1c7a", res: `{\n  "job_id": "job_4e8d1c7a",\n  "status": "RUNNING",\n  "sampled_fps": 5,\n  "processed_frames": 25,\n  "total_frames": 50,\n  "progress_pct": 50.0\n}` },
  { group: "Gateway Public API (:8000)", method: "GET", path: "/api/v1/jobs/{id}/results", links: "FR-023, FR-028", desc: "Retrieves completed or partial aggregated results for a finished video job.", req: "Path param: opaque job_id", curl: "curl http://localhost:8000/api/v1/jobs/job_4e8d1c7a/results", res: `{\n  "job_id": "job_4e8d1c7a",\n  "status": "COMPLETED",\n  "sampled_fps": 5,\n  "results": {\n    "detect": { "status": "ok", "artifact_id": "art_vid_01", "latency_ms": 4210 }\n  }\n}` },
  { group: "Gateway Public API (:8000)", method: "GET", path: "/api/v1/artifacts/{id}", links: "FR-022, FR-023, FR-032, NFR-013", desc: "Streams authorized local artifact by opaque ID with path-containment check. Expires after 1h TTL.", req: "Path param: opaque artifact_id", curl: "curl -O http://localhost:8000/api/v1/artifacts/art_7c2e1f", res: "// Binary stream (image/jpeg, image/png, or video/mp4)\n// 404 if expired or unknown" },
  { group: "Gateway Public API (:8000)", method: "GET", path: "/metrics", links: "NFR-010 (optional)", desc: "Prometheus-format operational metrics if optional monitoring profile is enabled.", req: "None", curl: "curl http://localhost:8000/metrics", res: "# HELP visionmesh_request_latency_ms ...\n# TYPE visionmesh_request_latency_ms histogram" },
  { group: "Internal Model Service API (private :8000)", method: "POST", path: "/infer", links: "FR-015–017", desc: "Internal inference endpoint called only by gateway over visionmesh-internal bridge network.", req: "request_id + media payload + optional confidence threshold", curl: "# Internal Docker network only\n# http://detect:8000/infer", res: `{\n  "status": "ok",\n  "model_version": "yolo11n.pt",\n  "device": "cpu",\n  "latency_ms": 42.1,\n  "predictions": [],\n  "artifact_id": "art_7c2e1f"\n}` },
  { group: "Internal Model Service API (private :8000)", method: "GET", path: "/model/info", links: "FR-035, NFR-008", desc: "Returns task name, weight version/checksum, runtime version, input size, and device.", req: "None", curl: "# Internal only: http://detect:8000/model/info", res: `{\n  "model_id": "detect",\n  "task": "detection",\n  "weight": "yolo11n.pt",\n  "checksum_sha256": "pending-s1",\n  "imgsz": 640,\n  "device": "cpu"\n}` },
  { group: "Internal Model Service API (private :8000)", method: "GET", path: "/health/live & /ready", links: "NFR-011", desc: "Container liveness & readiness. /ready returns 200 only after weights are loaded and warm-up completes.", req: "None", curl: "# Internal only: http://detect:8000/health/ready", res: `{ "status": "ready", "model_loaded": true, "warmed_up": true }` }
];

const ENVELOPES = {
  ok: `// HTTP 200 OK — all selected models succeeded
{
  "request_id": "req_9f3c2a1b",
  "status": "ok",
  "media_type": "image/jpeg",
  "total_latency_ms": 148.3,
  "results": {
    "detect": {
      "status": "ok",
      "model_version": "yolo11n.pt",
      "device": "cpu",
      "latency_ms": 62.4,
      "predictions": [{ "label": "person", "score": 0.91, "bbox": [120, 48, 290, 412] }],
      "artifact_id": "art_det_001",
      "error": null
    },
    "classification": {
      "status": "ok",
      "model_version": "yolo11n-cls.pt",
      "device": "cpu",
      "latency_ms": 21.8,
      "predictions": [{ "label": "street_sign", "score": 0.64 }],
      "artifact_id": "art_cls_001",
      "error": null
    }
  }
}`,
  partial: `// HTTP 200 OK — partial success (OBB timed out; siblings preserved!)
{
  "request_id": "req_4b1d8e02",
  "status": "partial",
  "media_type": "image/jpeg",
  "total_latency_ms": 30012.5,
  "results": {
    "detect": {
      "status": "ok",
      "model_version": "yolo11n.pt",
      "device": "cpu",
      "latency_ms": 68.2,
      "predictions": [{ "label": "car", "score": 0.87, "bbox": [40, 200, 310, 360] }],
      "artifact_id": "art_det_002",
      "error": null
    },
    "obb": {
      "status": "error",
      "model_version": "yolo11n-obb.pt",
      "device": "cpu",
      "latency_ms": 30000.0,
      "predictions": null,
      "artifact_id": null,
      "error": {
        "code": "SERVICE_TIMEOUT",
        "message": "Model service exceeded 30s deadline.",
        "retryable": true
      }
    }
  }
}`,
  empty: `// HTTP 200 OK — valid inference with ZERO objects found (NOT a failure)
{
  "request_id": "req_1a0f9c77",
  "status": "ok",
  "media_type": "image/png",
  "total_latency_ms": 94.1,
  "results": {
    "obb": {
      "status": "ok",
      "model_version": "yolo11n-obb.pt",
      "device": "cpu",
      "latency_ms": 92.6,
      "predictions": [],
      "artifact_id": "art_obb_empty_001",
      "error": null
    }
  }
}`
};

const TASK_SCHEMAS = {
  detect: `// Detection (FR-010) — axis-aligned boxes [x1, y1, x2, y2]
{
  "label": "person",
  "class_id": 0,
  "score": 0.91,
  "bbox_xyxy": [120.4, 48.2, 290.1, 412.7]
}`,
  seg: `// Instance Segmentation (FR-011) — box + polygon mask points
{
  "label": "car",
  "class_id": 2,
  "score": 0.88,
  "bbox_xyxy": [42.0, 180.5, 340.0, 390.2],
  "mask_polygon": [[44, 185], [160, 182], [338, 220], [332, 388]]
}`,
  pose: `// Pose Estimation (FR-012) — person box + 17 COCO keypoints [x, y, conf]
{
  "label": "person",
  "score": 0.93,
  "bbox_xyxy": [100.0, 40.0, 260.0, 420.0],
  "keypoints": [
    { "name": "nose", "x": 180.2, "y": 78.4, "conf": 0.98 },
    { "name": "left_shoulder", "x": 152.0, "y": 136.5, "conf": 0.95 }
  ]
}`,
  cls: `// Classification (FR-013) — ranked top-k classes
[
  { "rank": 1, "label": "golden_retriever", "class_id": 207, "score": 0.82 },
  { "rank": 2, "label": "labrador_retriever", "class_id": 208, "score": 0.11 },
  { "rank": 3, "label": "cocker_spaniel", "class_id": 219, "score": 0.03 }
]`,
  obb: `// Oriented Detection / OBB (FR-014) — 4-corner rotated box + angle
{
  "label": "plane",
  "class_id": 0,
  "score": 0.84,
  "corners_xy": [[112, 64], [198, 42], [216, 110], [130, 132]],
  "angle_deg": -14.5
}`
};

const SPRINTS = [
  { id: "S1", ver: "v0.1.0", name: "Foundation", state: "b", goal: "Reproducible skeleton: scope, stack, license, repo, schemas, CI, CPU/GPU feasibility, one model smoke.", items: "VM-001 to VM-005, VM-026", exit: "Clean checkout builds; valid one-model result; decisions recorded & re-estimated." },
  { id: "S2", ver: "v0.2.0", name: "Detection Slice", state: "muted", goal: "Image through gateway: detection service, registry, upload validation, first UI, contract/unit tests.", items: "VM-006 to VM-009", exit: "Gateway returns annotated detection; invalid media rejected with 415/422." },
  { id: "S3", ver: "v0.3.0", name: "Three Tasks", state: "muted", goal: "Add segmentation & pose services, schemas, concurrent fan-out, aggregation and failure injection.", items: "VM-010 to VM-012", exit: "Three tasks work individually/together; one failure preserves others." },
  { id: "S4", ver: "v0.4.0", name: "Five Tasks", state: "muted", goal: "Add classification & OBB services, rotated visualization, metadata and resource checks.", items: "VM-013 to VM-015", exit: "All five models pass individual and aggregate smoke." },
  { id: "S5", ver: "v0.5.0", name: "Video & UI", state: "muted", goal: "Bounded decode, async video jobs, opaque artifacts, progress, comparison and raw JSON UI.", items: "VM-016 to VM-018", exit: "Image/video flows reach visible terminal outcomes under approved limits." },
  { id: "S6", ver: "v0.6.0", name: "Resilience", state: "muted", goal: "Hardened Compose: private network, health probes, limits, timeout, queue, cleanup, crash/restart tests.", items: "VM-019, VM-020", exit: "Clean launch and partial success / overload verified." },
  { id: "S7", ver: "v0.7.0", name: "Evidence", state: "muted", goal: "Five labeled datasets/evaluations, benchmark matrix (BM-001–014), profiling, 3 failure analyses.", items: "VM-021 to VM-023", exit: "Reproducible measured evidence and limitations recorded." },
  { id: "S8", ver: "v1.0.0", name: "Release", state: "g", goal: "Regression, fixes, docs, demo, packaging, release tag and traceability audit.", items: "VM-024, VM-025", exit: "Approved P0 gates pass; no open critical issue; traceability complete." }
];

const BLOCKERS = [
  { id: "BL-01", q: "Local academic/demo, internal product, or public hosted product?", impact: "Determines security, availability, auth & licensing", owner: "Product owner", group: "product", state: "Open" },
  { id: "BL-02", q: "Deadline and available engineering, ML & QA capacity?", impact: "24 working-day estimate cannot be calendar commitment", owner: "Product owner", group: "product", state: "Open" },
  { id: "BL-03", q: "Can project comply with AGPL-3.0 or is commercial licensing needed?", impact: "Local pyproject.toml confirms AGPL-3.0; constrains redistribution", owner: "Product owner / legal", group: "product", state: "Open" },
  { id: "BL-04", q: "Which labeled datasets are available and what use is permitted?", impact: "4 starter YAMLs verified (~49 MB); Classification subset still needed", owner: "ML owner", group: "eng", state: "Open" },
  { id: "BL-05", q: "What CPU, GPU, VRAM, RAM, disk & OS are available?", impact: "Determines model sizes, concurrency & video limits", owner: "Engineering", group: "eng", state: "Open" },
  { id: "BL-06", q: "Is short-video P0 for first release?", impact: "Expands jobs, queueing, retention & test scope", owner: "Product owner", group: "product", state: "Open" },
  { id: "BL-07", q: "What does production level mean: local demo or operated service?", impact: "PRD defers auth, tenancy, K8s & distributed GPU", owner: "Product owner", group: "product", state: "Open" },
  { id: "BL-08", q: "What quality and latency thresholds define success?", impact: "No thresholds are supplied in PRD", owner: "Product & engineering", group: "eng", state: "Open" },
  { id: "BL-09", q: "Are the five YOLO11 task variants mandatory?", impact: "Local Ultralytics has BOTH YOLO11 & YOLO26 configs for all 5 tasks", owner: "Product & ML owner", group: "eng", state: "Open" },
  { id: "BL-10", q: "Who owns each workstream?", impact: "Capacity and accountability unspecified", owner: "Delivery lead", group: "product", state: "Open" }
];

// ----- Navigation -----
document.querySelectorAll(".nav-item").forEach(btn => {
  btn.addEventListener("click", () => {
    const target = btn.dataset.target;
    document.querySelectorAll(".nav-item").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    document.querySelectorAll(".section").forEach(s => s.classList.remove("active"));
    document.getElementById(target).classList.add("active");
    window.scrollTo({ top: 0, behavior: "instant" });
  });
});

// ----- Invert B/W theme toggle -----
document.getElementById("themeToggle").addEventListener("click", () => {
  document.body.classList.toggle("theme-dark");
});

// ----- Architecture Inspector -----
function renderNodeInspector(key) {
  const n = ARCH_NODES[key];
  if (!n) return;
  document.getElementById("nodeInspector").innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
      <h3 style="margin:0;">${n.title}</h3>
      <span class="badge ${n.badgeClass}">${n.badge}</span>
    </div>
    <p style="margin-top:10px;font-size:12.5px;">${n.role}</p>
    <div class="inspector-kv">
      <div class="inspector-k">Exposure</div><div class="mono" style="font-size:11px;">${n.exposure}</div>
      <div class="inspector-k">Ports</div><div class="mono" style="font-size:11px;">${n.ports}</div>
      <div class="inspector-k">Stack</div><div style="font-size:11.5px;">${n.stack}</div>
      <div class="inspector-k">FR/NFR</div><div class="mono" style="font-size:11px;">${n.links}</div>
    </div>
    <div class="callout" style="margin-top:12px;margin-bottom:0;font-size:11.5px;">
      <div class="callout-title">Notes</div>
      ${n.notes}
    </div>
  `;
}

document.querySelectorAll("#archSvg .svg-node").forEach(node => {
  node.addEventListener("click", () => {
    document.querySelectorAll("#archSvg .svg-node").forEach(n => n.classList.remove("selected"));
    node.classList.add("selected");
    renderNodeInspector(node.dataset.node);
  });
});
renderNodeInspector("gateway");

// Architecture traffic mode buttons
function clearArchModes() {
  document.querySelectorAll("#archSvg .svg-edge").forEach(e => {
    e.classList.remove("active-b", "active-g", "active-r");
    e.setAttribute("marker-end", "url(#arrow-blk)");
  });
  document.querySelectorAll("#archSvg .svg-node").forEach(n => {
    n.classList.remove("state-ok", "state-err", "state-active");
  });
}

function setEdge(id, cls, marker) {
  const el = document.getElementById(id);
  if (!el) return;
  el.classList.add(cls);
  el.setAttribute("marker-end", `url(#${marker})`);
}

function setNodeState(key, cls) {
  const el = document.querySelector(`#archSvg .svg-node[data-node="${key}"]`);
  if (el) el.classList.add(cls);
}

const ARCH_CAPTIONS = {
  all: "Private Docker bridge network isolates all 5 model workers",
  image: "Blue dashed = concurrent HTTPX POST /infer fan-out (30s deadline per model)",
  video: "Blue dashed = MP4 validated, job queued in SQLite (HTTP 202), sampled @5 FPS",
  fault: "Red = OBB timed out • Green = 4 sibling services preserved (HTTP 200 partial)"
};

document.querySelectorAll("[data-arch-mode]").forEach(btn => {
  btn.addEventListener("click", () => {
    const mode = btn.dataset.archMode;
    document.querySelectorAll("[data-arch-mode]").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    clearArchModes();
    document.getElementById("archModeCaption").textContent = ARCH_CAPTIONS[mode];

    if (mode === "image") {
      ["e-browser-ui", "e-ui-gw", "e-gw-det", "e-gw-seg", "e-gw-pose", "e-gw-cls", "e-gw-obb"].forEach(id => setEdge(id, "active-b", "arrow-b"));
      ["gateway", "detect", "seg", "pose", "cls", "obb"].forEach(k => setNodeState(k, "state-active"));
      setEdge("e-workers-vol", "active-g", "arrow-g");
    } else if (mode === "video") {
      ["e-browser-ui", "e-ui-gw", "e-gw-sqlite", "e-gw-det", "e-gw-pose", "e-workers-vol"].forEach(id => setEdge(id, "active-b", "arrow-b"));
      ["gateway", "sqlite", "artifacts", "detect", "pose"].forEach(k => setNodeState(k, "state-active"));
    } else if (mode === "fault") {
      setEdge("e-browser-ui", "active-b", "arrow-b");
      setEdge("e-ui-gw", "active-b", "arrow-b");
      ["e-gw-det", "e-gw-seg", "e-gw-pose", "e-gw-cls"].forEach(id => setEdge(id, "active-g", "arrow-g"));
      ["detect", "seg", "pose", "cls"].forEach(k => setNodeState(k, "state-ok"));
      setEdge("e-gw-obb", "active-r", "arrow-r");
      setNodeState("obb", "state-err");
      setNodeState("gateway", "state-active");
    }
  });
});

// ----- Flow Simulator -----
let currentFlow = "image";
let currentStep = 0;
let playTimer = null;

function renderFlow() {
  const flow = FLOWS[currentFlow];
  document.getElementById("flowSummary").textContent = flow.summary;
  const stepsEl = document.getElementById("flowSteps");
  stepsEl.innerHTML = flow.steps.map((s, idx) => {
    let cls = "flow-step";
    if (idx === currentStep) cls += s.status === "r" ? " err-r" : " current";
    else if (idx < currentStep) cls += s.status === "r" ? " err-r" : " done-g";
    return `
      <div class="${cls}" data-step-idx="${idx}">
        <div class="flow-step-num"><span>STEP ${s.num}</span><span class="badge ${s.status}">${idx === currentStep ? "ACTIVE" : idx < currentStep ? "DONE" : "WAIT"}</span></div>
        <div class="flow-step-title">${s.title}</div>
        <div class="flow-step-actor">${s.actor}</div>
      </div>
    `;
  }).join("");

  stepsEl.querySelectorAll(".flow-step").forEach(el => {
    el.addEventListener("click", () => {
      stopPlay();
      currentStep = Number(el.dataset.stepIdx);
      renderFlow();
    });
  });

  const active = flow.steps[currentStep];
  document.getElementById("flowDetail").innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
      <div style="font-weight:700;font-size:14px;">Step ${active.num}: ${active.title}</div>
      <span class="badge ${active.status}">${active.actor}</span>
    </div>
    <p style="margin-top:8px;margin-bottom:0;font-size:13px;">${active.desc}</p>
  `;
}

function stopPlay() {
  if (playTimer) {
    clearInterval(playTimer);
    playTimer = null;
    document.getElementById("flowPlay").textContent = "▶ Play";
  }
}

document.querySelectorAll("[data-flow]").forEach(btn => {
  btn.addEventListener("click", () => {
    stopPlay();
    document.querySelectorAll("[data-flow]").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    currentFlow = btn.dataset.flow;
    currentStep = 0;
    renderFlow();
  });
});

document.getElementById("flowPrev").addEventListener("click", () => {
  stopPlay();
  currentStep = Math.max(0, currentStep - 1);
  renderFlow();
});
document.getElementById("flowNext").addEventListener("click", () => {
  stopPlay();
  currentStep = Math.min(FLOWS[currentFlow].steps.length - 1, currentStep + 1);
  renderFlow();
});
document.getElementById("flowPlay").addEventListener("click", () => {
  if (playTimer) return stopPlay();
  document.getElementById("flowPlay").textContent = "⏸ Pause";
  playTimer = setInterval(() => {
    if (currentStep < FLOWS[currentFlow].steps.length - 1) {
      currentStep++;
      renderFlow();
    } else {
      stopPlay();
    }
  }, 1400);
});
renderFlow();

// ----- Use Case Inspector -----
function renderUC(id) {
  const u = USE_CASES[id];
  if (!u) return;
  document.getElementById("ucInspector").innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;">
      <h3 style="margin:0;">${id}: ${u.title}</h3>
      <span class="badge ${u.pri.includes("BL") ? "r" : "b"}">${u.pri}</span>
    </div>
    <p style="margin-top:10px;font-size:12.5px;">${u.desc}</p>
    <div class="inspector-kv">
      <div class="inspector-k">Actors</div><div style="font-size:12px;">${u.actors}</div>
      <div class="inspector-k">Links</div><div class="mono" style="font-size:11px;">${u.links}</div>
    </div>
  `;
}
document.querySelectorAll("#useCaseSvg .svg-node").forEach(el => {
  el.addEventListener("click", () => {
    document.querySelectorAll("#useCaseSvg .svg-node").forEach(x => x.classList.remove("selected"));
    el.classList.add("selected");
    renderUC(el.dataset.uc);
  });
});
renderUC("UC-01");

// ----- API Explorer -----
function renderApiDetail(idx) {
  const ep = API_ENDPOINTS[idx];
  document.getElementById("apiDetail").innerHTML = `
    <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:10px;">
      <span class="method ${ep.method}">${ep.method}</span>
      <code style="font-size:14px;font-weight:700;">${ep.path}</code>
      <span class="badge muted">${ep.links}</span>
    </div>
    <p style="font-size:13px;">${ep.desc}</p>
    <h3>Request Input</h3>
    <pre class="code-block">${ep.req}</pre>
    <h3>Example Call</h3>
    <pre class="code-block">${ep.curl}</pre>
    <h3>Response Example</h3>
    <pre class="code-block">${ep.res}</pre>
  `;
}

function initApiList() {
  const listEl = document.getElementById("apiList");
  let lastGroup = "";
  let html = "";
  API_ENDPOINTS.forEach((ep, i) => {
    if (ep.group !== lastGroup) {
      html += `<div class="api-group-title">${ep.group}</div>`;
      lastGroup = ep.group;
    }
    html += `<button class="api-item ${i === 0 ? "active" : ""}" data-api-idx="${i}">
      <span class="method ${ep.method}">${ep.method}</span>
      <span>${ep.path}</span>
    </button>`;
  });
  listEl.innerHTML = html;
  listEl.querySelectorAll(".api-item").forEach(btn => {
    btn.addEventListener("click", () => {
      listEl.querySelectorAll(".api-item").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      renderApiDetail(Number(btn.dataset.apiIdx));
    });
  });
  renderApiDetail(0);
}
initApiList();

// Envelope & Schema tabs
document.getElementById("envelopeCode").textContent = ENVELOPES.ok;
document.querySelectorAll("#envelopeTabs .tab-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#envelopeTabs .tab-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById("envelopeCode").textContent = ENVELOPES[btn.dataset.env];
  });
});

document.getElementById("schemaCode").textContent = TASK_SCHEMAS.detect;
document.querySelectorAll("#schemaTabs .tab-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#schemaTabs .tab-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById("schemaCode").textContent = TASK_SCHEMAS[btn.dataset.schema];
  });
});

// ----- Sprints -----
function renderSprintDetail(idx) {
  const s = SPRINTS[idx];
  document.getElementById("sprintDetail").innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
      <div style="font-weight:700;font-size:15px;">${s.id} • ${s.name} (${s.ver})</div>
      <span class="badge ${s.state}">${s.items}</span>
    </div>
    <p style="margin-top:8px;font-size:13px;"><strong>Goal:</strong> ${s.goal}</p>
    <p style="margin-bottom:0;font-size:13px;"><strong>Exit Gate:</strong> ${s.exit}</p>
  `;
}

const sprintGrid = document.getElementById("sprintGrid");
sprintGrid.innerHTML = SPRINTS.map((s, i) => `
  <div class="card clickable ${i === 0 ? "selected" : ""}" data-sprint-idx="${i}">
    <div style="display:flex;justify-content:space-between;align-items:center;">
      <strong class="mono">${s.id}</strong>
      <span class="badge ${s.state}">${s.ver}</span>
    </div>
    <div style="font-weight:700;margin-top:6px;">${s.name}</div>
    <div class="mono" style="font-size:10px;color:var(--fg-muted);margin-top:4px;">${s.items}</div>
  </div>
`).join("");
sprintGrid.querySelectorAll("[data-sprint-idx]").forEach(el => {
  el.addEventListener("click", () => {
    sprintGrid.querySelectorAll("[data-sprint-idx]").forEach(x => x.classList.remove("selected"));
    el.classList.add("selected");
    renderSprintDetail(Number(el.dataset.sprintIdx));
  });
});
renderSprintDetail(0);

// ----- Blockers Filter -----
let bFilter = "all";
let bQuery = "";

function renderBlockers() {
  const rows = BLOCKERS.filter(b => {
    const matchGroup = bFilter === "all" || b.group === bFilter;
    const hay = `${b.id} ${b.q} ${b.impact} ${b.owner}`.toLowerCase();
    return matchGroup && hay.includes(bQuery);
  });
  document.getElementById("blockerBody").innerHTML = rows.map(b => `
    <tr>
      <td class="mono"><strong>${b.id}</strong></td>
      <td>${b.q}</td>
      <td>${b.impact}</td>
      <td>${b.owner}</td>
      <td><span class="badge r">${b.state}</span></td>
    </tr>
  `).join("");
}

document.getElementById("blockerSearch").addEventListener("input", e => {
  bQuery = e.target.value.toLowerCase();
  renderBlockers();
});
document.querySelectorAll("[data-bfilter]").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("[data-bfilter]").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    bFilter = btn.dataset.bfilter;
    renderBlockers();
  });
});
renderBlockers();
