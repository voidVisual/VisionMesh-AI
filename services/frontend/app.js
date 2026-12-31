const API_BASE = window.VISIONMESH_API_BASE || "http://127.0.0.1:8000";
document.getElementById("apiBaseLabel").textContent = API_BASE;

let mode = "image";
let selectedFile = null;
let healthMap = {};
let lastPayload = null;
let pollTimer = null;

const MODELS_FALLBACK = [
  { id: "detect", task: "detection", weight: "yolo11n.pt", imgsz: 640 },
  { id: "segmentation", task: "instance_segmentation", weight: "yolo11n-seg.pt", imgsz: 640 },
  { id: "pose", task: "pose_estimation", weight: "yolo11n-pose.pt", imgsz: 640 },
  { id: "classification", task: "classification", weight: "yolo11n-cls.pt", imgsz: 224 },
  { id: "obb", task: "oriented_detection", weight: "yolo11n-obb.pt", imgsz: 1024 }
];
let models = [...MODELS_FALLBACK];

const fileInput = document.getElementById("fileInput");
const dropzone = document.getElementById("dropzone");
const runBtn = document.getElementById("runBtn");
const errorBanner = document.getElementById("errorBanner");

function showError(msg) {
  errorBanner.textContent = msg;
  errorBanner.hidden = false;
}
function clearError() {
  errorBanner.hidden = true;
  errorBanner.textContent = "";
}

function getSelectedModelIds() {
  return Array.from(document.querySelectorAll("input[name='model']:checked")).map(i => i.value);
}

function updateVideoEta() {
  const frames = Number(document.getElementById("videoFramesInput").value || 30);
  const fps = Number(document.getElementById("videoFpsInput").value || 24);
  const modelCount = Math.max(1, getSelectedModelIds().length);
  // Based on live YOLO26s CPU benchmark (~0.71s/frame at 5 parallel models)
  const perFrameS = 0.25 + modelCount * 0.092;
  const estS = Math.round(frames * perFrameS);
  document.getElementById("videoEtaText").textContent = `Output: ${fps} FPS · ${frames} sampled frames · est. ~${estS}s on CPU`;
}

function updateRunButton() {
  runBtn.disabled = !(selectedFile && getSelectedModelIds().length > 0);
  updateVideoEta();
}

function renderModels() {
  const list = document.getElementById("modelList");
  list.innerHTML = models.map(m => {
    const h = healthMap[m.id];
    const readyText = h ? (h.ready ? "ready" : (h.error || "unavailable")) : "unknown";
    const pillClass = h && h.ready ? "pill ok" : (h ? "pill err" : "pill");
    return `
      <div class="model-item">
        <label>
          <input type="checkbox" name="model" value="${m.id}" checked />
          <span><strong>${m.id}</strong><br/><span class="hint">${m.weight} · imgsz ${m.imgsz}</span></span>
        </label>
        <span class="${pillClass}">${readyText}</span>
      </div>`;
  }).join("");
  list.querySelectorAll("input[name='model']").forEach(cb => cb.addEventListener("change", updateRunButton));
  const readyCount = Object.values(healthMap).filter(h => h.ready).length;
  document.getElementById("modelSummaryPill").textContent = `${readyCount}/${models.length} ready`;
  updateRunButton();
}

async function fetchStatus() {
  const gwPill = document.getElementById("gatewayStatus");
  try {
    const ready = await fetch(`${API_BASE}/health/ready`);
    gwPill.textContent = ready.ok ? "Gateway Ready" : "Gateway Not Ready";
    gwPill.className = ready.ok ? "pill ok" : "pill err";
    const reg = await fetch(`${API_BASE}/api/v1/models`);
    if (reg.ok) models = (await reg.json()).models || models;
    const mh = await fetch(`${API_BASE}/api/v1/models/health`);
    if (mh.ok) healthMap = (await mh.json()).models || {};
  } catch {
    gwPill.textContent = "Gateway Offline";
    gwPill.className = "pill err";
  }
  renderModels();
}

function setFile(file) {
  clearError();
  selectedFile = file;
  const card = document.getElementById("filePreviewCard");
  const img = document.getElementById("previewImg");
  if (!file) {
    card.hidden = true;
    img.hidden = true;
    updateRunButton();
    return;
  }
  document.getElementById("fileName").textContent = file.name;
  document.getElementById("fileMeta").textContent = `${(file.size / 1024).toFixed(1)} KB · ${file.type || "unknown"}`;
  if (mode === "image" && file.type.startsWith("image/")) {
    img.src = URL.createObjectURL(file);
    img.hidden = false;
  } else {
    img.hidden = true;
  }
  card.hidden = false;
  updateRunButton();
}

fileInput.addEventListener("change", e => setFile(e.target.files[0] || null));
document.getElementById("removeFileBtn").addEventListener("click", () => {
  fileInput.value = "";
  setFile(null);
});
dropzone.addEventListener("dragover", e => { e.preventDefault(); dropzone.classList.add("dragover"); });
dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
dropzone.addEventListener("drop", e => {
  e.preventDefault();
  dropzone.classList.remove("dragover");
  if (e.dataTransfer.files[0]) setFile(e.dataTransfer.files[0]);
});
document.getElementById("selectAllBtn").addEventListener("click", () => {
  document.querySelectorAll("input[name='model']").forEach(cb => { cb.checked = true; });
  updateRunButton();
});
document.getElementById("confInput").addEventListener("input", e => {
  document.getElementById("confVal").textContent = Number(e.target.value).toFixed(2);
});
document.getElementById("videoFpsInput").addEventListener("input", e => {
  document.getElementById("videoFpsVal").textContent = e.target.value;
  updateVideoEta();
});
document.getElementById("videoFramesInput").addEventListener("input", e => {
  document.getElementById("videoFramesVal").textContent = e.target.value;
  updateVideoEta();
});
document.getElementById("refreshHealthBtn").addEventListener("click", fetchStatus);
document.querySelectorAll(".tab[data-mode]").forEach(btn => {
  btn.addEventListener("click", () => {
    mode = btn.dataset.mode;
    document.querySelectorAll(".tab[data-mode]").forEach(b => {
      b.classList.toggle("active", b === btn);
      b.setAttribute("aria-selected", String(b === btn));
    });
    fileInput.accept = mode === "image" ? "image/jpeg,image/png,image/webp" : "video/mp4";
    document.getElementById("videoOptions").hidden = mode !== "video";
    document.getElementById("modeHint").textContent = mode === "image" ? "JPEG, PNG or WebP · up to 10 MB" : "MP4 · up to 50 MB, configurable FPS & frames";
    document.getElementById("fileLimitText").textContent = mode === "image" ? "Accepted: JPEG, PNG, WebP (≤10 MB)" : "Accepted: MP4 (≤50 MB)";
    setFile(null);
  });
});

function renderResults(payload) {
  lastPayload = payload;
  document.getElementById("resultsCard").hidden = false;
  const pill = document.getElementById("resultStatusPill");
  const isOk = ["ok", "COMPLETED"].includes(payload.status);
  pill.textContent = String(payload.status || "ok").toUpperCase();
  pill.className = isOk ? "pill ok" : "pill err";
  const firstRes = Object.values(payload.results || {})[0];
  const renderTime = firstRes && firstRes.render_time_s != null ? `Rendered in ${firstRes.render_time_s}s` : "";
  document.getElementById("totalLatency").textContent = payload.total_latency_ms != null ? `${payload.total_latency_ms} ms total` : renderTime;
  document.getElementById("rawJson").textContent = JSON.stringify(payload, null, 2);

  const grid = document.getElementById("resultGrid");
  grid.innerHTML = Object.entries(payload.results || {}).map(([id, r]) => {
    if (r.status === "error") {
      const code = r.error ? r.error.code : "ERROR";
      const msg = r.error ? r.error.message : "Model service failed.";
      return `<div class="result-item err"><div class="row-between"><strong>${id}</strong><span class="pill err">${code}</span></div><p class="subtitle">${msg}</p></div>`;
    }
    const preds = Array.isArray(r.predictions) ? r.predictions : [];
    const isVideo = r.media_type === "video/mp4" || (r.artifact_id && r.artifact_id.startsWith("art_vid_"));
    const mediaHtml = r.artifact_id
      ? (isVideo
        ? `<video controls muted loop playsinline preload="metadata" src="${API_BASE}/api/v1/artifacts/${encodeURIComponent(r.artifact_id)}"></video>`
        : `<img src="${API_BASE}/api/v1/artifacts/${encodeURIComponent(r.artifact_id)}" alt="${id} annotated output" />`)
      : "";
    const metaExtra = r.frames_processed ? ` · ${r.frames_processed} frames @ ${r.output_fps || 24} FPS (${r.video_duration_s || "?"}s)` : "";
    const tagsHtml = preds.length > 0
      ? `<div class="pred-tags">${preds.slice(0, 6).map(p => `<span class="pred-tag">${p.label} ${typeof p.score === "number" ? p.score.toFixed(2) : ""}</span>`).join("")}${preds.length > 6 ? `<span class="pred-tag">+${preds.length - 6} more</span>` : ""}</div>`
      : `<div class="pred-tags"><span class="pred-tag">0 objects detected (valid)</span></div>`;
    return `<div class="result-item"><div class="row-between"><strong>${id}</strong><span class="pill ok">${r.latency_ms} ms</span></div>${mediaHtml}${tagsHtml}<div class="hint">${r.model_version} · ${r.device} · ${preds.length} prediction(s)${metaExtra}</div></div>`;
  }).join("");
}

async function pollJob(jobId) {
  document.getElementById("jobCard").hidden = false;
  clearInterval(pollTimer);
  pollTimer = setInterval(async () => {
    const resp = await fetch(`${API_BASE}/api/v1/jobs/${encodeURIComponent(jobId)}`);
    if (!resp.ok) { clearInterval(pollTimer); return; }
    const job = await resp.json();
    document.getElementById("jobStatusPill").textContent = job.status;
    document.getElementById("jobMeta").textContent = `${job.job_id} · ${job.processed_frames}/${job.total_frames} frames · ${job.sampled_fps} sampled FPS`;
    document.getElementById("jobProgressBar").style.width = `${job.progress_pct}%`;
    if (["COMPLETED", "PARTIAL", "FAILED"].includes(job.status)) {
      clearInterval(pollTimer);
      const resResp = await fetch(`${API_BASE}/api/v1/jobs/${encodeURIComponent(jobId)}/results`);
      if (resResp.ok) renderResults(await resResp.json());
    }
  }, 1500);
}

runBtn.addEventListener("click", async () => {
  clearError();
  const ids = getSelectedModelIds();
  if (!selectedFile || ids.length === 0) return showError("Select media and at least one model.");

  const form = new FormData();
  form.append("file", selectedFile);
  form.append("models", ids.join(","));
  if (mode === "image") {
    form.append("confidence", document.getElementById("confInput").value);
  } else {
    form.append("output_fps", document.getElementById("videoFpsInput").value);
    form.append("max_frames", document.getElementById("videoFramesInput").value);
  }

  runBtn.disabled = true;
  runBtn.textContent = "Running…";
  try {
    const endpoint = mode === "image" ? "/api/v1/inference/image" : "/api/v1/inference/video";
    const resp = await fetch(`${API_BASE}${endpoint}`, { method: "POST", body: form });
    const body = await resp.json();
    if (!resp.ok) {
      const msg = body.error ? `${body.error.code}: ${body.error.message}` : `HTTP ${resp.status}`;
      showError(msg);
      return;
    }
    if (mode === "image") renderResults(body);
    else pollJob(body.job_id);
  } catch {
    showError("Unable to reach gateway at " + API_BASE);
  } finally {
    runBtn.textContent = "Run inference →";
    updateRunButton();
  }
});

document.getElementById("copyJsonBtn").addEventListener("click", () => {
  if (lastPayload) navigator.clipboard.writeText(JSON.stringify(lastPayload, null, 2));
});

renderModels();
fetchStatus();
