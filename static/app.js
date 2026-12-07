// Cinema Lighting Forensics Studio — Persistent History, AI Analysis & Blender Live Control
const SVG_NS = "http://www.w3.org/2000/svg";
const OX = 360, OY = 225, PX = 64;
const E_OX = 360, E_FLOOR_Y = 148, E_PX_X = 64, E_PX_Z = 27; // Aligned 1:1 with top-down X axis

let shots = [];
let baselineShots = {};
let currentShot = null;
let selectedRef = { kind: "light", id: "key" };
let dragState = null;
let panState = null;
let elevDragState = null;
let plotVB = { x: -40, y: -30, w: 800, h: 520 }; // Dynamic viewBox for zoom & pan
let undoStack = [];
let redoStack = [];
let pollTimer = null;

function updatePendingOverlay() {
  const ov = document.getElementById("plot-overlay");
  if (!ov || !currentShot) return;
  const st = currentShot.status;
  if (st === "pending" || st === "analyzing") {
    ov.style.display = "flex";
    const title = document.getElementById("ov-title");
    const desc = document.getElementById("ov-desc");
    const btn = document.getElementById("btn-run-study");
    if (st === "analyzing") {
      title.textContent = "⏳ Estudio en cola para Antigravity";
      desc.textContent = "He copiado 'Analiza el estudio de luz pendiente' al portapapeles. Pégalo (Ctrl+V) en el chat de Antigravity y esta pantalla se actualizará sola en cuanto termine.";
      btn.textContent = "📋 Volver a copiar comando";
      startPollingForResult(currentShot.id);
    } else {
      title.textContent = "Frame listo para estudio de iluminación";
      desc.textContent = "Pulsa el botón para lanzar el estudio forense completo (distancias, cámara, habitación, temperaturas Kelvin, geles/colores e intensidades). No enviará nada a Blender hasta que pulses 'Enviar a Blender'.";
      btn.textContent = "🎬 Ejecutar estudio de luz";
    }
  } else {
    ov.style.display = "none";
    stopPolling();
  }
}

function startPollingForResult(shotId) {
  stopPolling();
  pollTimer = setInterval(async () => {
    try {
      const r = await fetch("/api/shots");
      const d = await r.json();
      const updated = (d.shots || []).find(s => s.id === shotId);
      if (updated && updated.status !== "pending" && updated.status !== "analyzing" && (updated.lights || []).length > 0) {
        stopPolling();
        shots = d.shots;
        baselineShots[updated.id] = JSON.stringify(updated);
        loadShot(updated);
        toast(`¡Estudio de luz completado para '${updated.title}'!`);
      }
    } catch (_) {}
  }, 2000);
}

function stopPolling() {
  if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
}

function pushUndo() {
  if (!currentShot) return;
  undoStack.push(JSON.stringify(currentShot));
  if (undoStack.length > 40) undoStack.shift();
  redoStack = [];
  updateUndoButtons();
}

function updateUndoButtons() {
  const u = document.getElementById("btn-undo");
  const r = document.getElementById("btn-redo");
  if (u) u.disabled = undoStack.length === 0;
  if (r) r.disabled = redoStack.length === 0;
}

function doUndo() {
  if (undoStack.length === 0 || !currentShot) return;
  redoStack.push(JSON.stringify(currentShot));
  currentShot = JSON.parse(undoStack.pop());
  updateUndoButtons();
  renderAll();
  saveCurrentShotSilent();
  toast("Acción deshecha (Ctrl+Z).");
}

function doRedo() {
  if (redoStack.length === 0 || !currentShot) return;
  undoStack.push(JSON.stringify(currentShot));
  currentShot = JSON.parse(redoStack.pop());
  updateUndoButtons();
  renderAll();
  saveCurrentShotSilent();
  toast("Acción rehecha (Ctrl+Y).");
}

const DIFFUSION_PRESETS = [
  "Bare / Sin difusión (0 stops)",
  "LEE 252 1/8 White (< 0.25 stop)",
  "LEE 251 1/4 White (~0.4 stop)",
  "LEE 410 Opal + 1/4 CTS (~0.5 stop)",
  "LEE 250 1/2 White (~0.8 stop)",
  "LEE 216 Full White (~1.2 stops)",
  "1/4 Grid Cloth (~0.7 stop)",
  "1/2 Grid Cloth / LEE 250 (~1.2 stops)",
  "Full Grid Cloth (~2.2 stops)",
  "Magic Cloth (~2.2 stops)",
  "Unbleached Muslin Bounce (~2.0 stops)",
  "Difusa ambiental ultra-blanda"
];

function toast(msg, isError = false) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.style.borderColor = isError ? "#ef4444" : "#38bdf8";
  el.style.display = "block";
  clearTimeout(el._t);
  el._t = setTimeout(() => (el.style.display = "none"), 5000);
}

function m2sx(mx) { return OX + mx * PX; }
function m2sy(my) { return OY - my * PX; }
function sx2m(sx) { return Math.round(((sx - OX) / PX) * 20) / 20; }
function sy2m(sy) { return Math.round(((OY - sy) / PX) * 20) / 20; }

function dist2D(a, b) { return Math.hypot((a.x || 0) - (b.x || 0), (a.y || 0) - (b.y || 0)); }
function dist3D(a, b) { return Math.hypot((a.x || 0) - (b.x || 0), (a.y || 0) - (b.y || 0), (a.z || 0) - (b.z || 0)); }
function angularSizeDeg(widthM, distM) { return distM <= 0.05 ? 90 : (2 * Math.atan(widthM / (2 * distM)) * 180) / Math.PI; }
function qualityFromTheta(theta) {
  if (theta < 5) return "Hard (< 5°)";
  if (theta < 12) return "Medium-Hard";
  if (theta < 22) return "Medium-Soft";
  if (theta < 40) return "Soft";
  return "Ultra-Soft";
}
function kelvinToHex(k) {
  if (k <= 3200) return "#ff9f43";
  if (k <= 4200) return "#feca57";
  if (k <= 5000) return "#fde68a";
  if (k <= 5600) return "#f8fafc";
  return "#93c5fd";
}

function svgEl(tag, attrs = {}, parent = null) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  if (parent) parent.appendChild(el);
  return el;
}

async function init() {
  const shotsRes = await fetch("/api/shots");
  const shotsData = await shotsRes.json();

  shots = shotsData.shots || [];
  shots.forEach(s => { if (!baselineShots[s.id]) baselineShots[s.id] = JSON.stringify(s); });
  if (shots.length > 0) loadShot(shots[0]);
  renderHistory();

  bindToolbar();
  bindSvgDrag();
  bindElevationDrag();
}

function renderHistory() {
  const list = document.getElementById("history-list");
  document.getElementById("hist-count").textContent = shots.length;
  list.innerHTML = "";
  shots.forEach(s => {
    const card = document.createElement("div");
    card.className = "hist-card" + (currentShot && currentShot.id === s.id ? " active" : "");
    const nLights = (s.lights || []).length;
    const focal = s.camera?.focal_mm ? `${s.camera.focal_mm}mm` : "";
    card.innerHTML = `
      <img class="hist-thumb" src="${s.image || ""}" alt="" />
      <div class="hist-meta">
        <div class="hist-title">${s.title || s.id}</div>
        <div class="hist-sub">${focal} · ${nLights} luz${nLights === 1 ? "" : "es"}</div>
      </div>
      <button class="hist-del" title="Eliminar del historial">×</button>
    `;
    card.onclick = async (e) => {
      if (e.target.classList.contains("hist-del")) {
        e.stopPropagation();
        if (shots.length <= 1) { toast("Debe quedar al menos un estudio en el historial.", true); return; }
        const r = await fetch(`/api/shots/${encodeURIComponent(s.id)}`, { method: "DELETE" });
        const d = await r.json();
        shots = d.shots || [];
        if (currentShot && currentShot.id === s.id && shots.length > 0) loadShot(shots[0]);
        renderHistory();
        toast("Estudio eliminado del historial.");
        return;
      }
      if (currentShot && currentShot.id !== s.id) {
        await saveCurrentShotSilent();
        loadShot(s);
        renderHistory();
      }
    };
    list.appendChild(card);
  });
}

async function saveCurrentShotSilent() {
  if (!currentShot) return;
  try {
    const res = await fetch("/api/shots/save", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(currentShot)
    });
    const d = await res.json();
    if (d.shots) shots = d.shots;
  } catch (_) {}
}

function loadShot(shot) {
  currentShot = JSON.parse(JSON.stringify(shot));
  undoStack = [];
  redoStack = [];
  updateUndoButtons();
  document.getElementById("ref-img").src = currentShot.image || "";
  document.getElementById("shot-notes").textContent = currentShot.notes || "Arrastra cualquier elemento en la planta cenital para recalcular distancias, tamaño angular θ y parámetros Blender en tiempo real.";
  selectedRef = currentShot.lights?.length ? { kind: "light", id: currentShot.lights[0].id } : { kind: "camera", id: "camera" };
  fitPlotToView();
  renderAll();
}

function fitPlotToView() {
  if (!currentShot) return;
  const pts = [];
  const push = (x, y) => pts.push([m2sx(x || 0), m2sy(y || 0)]);
  push(currentShot.subject?.x, currentShot.subject?.y);
  push(currentShot.camera?.x, currentShot.camera?.y);
  if (currentShot.background) {
    const bw = (currentShot.background.width || 4) / 2;
    push((currentShot.background.x || 0) - bw, currentShot.background.y);
    push((currentShot.background.x || 0) + bw, currentShot.background.y);
  }
  if (currentShot.room) {
    const r = currentShot.room;
    push((r.center_x || 0) - r.width / 2, (r.center_y || 0) - r.depth / 2);
    push((r.center_x || 0) + r.width / 2, (r.center_y || 0) + r.depth / 2);
  }
  (currentShot.lights || []).forEach(l => push(l.x, l.y));
  (currentShot.modifiers || []).forEach(m => push(m.x, m.y));

  let minX = Math.min(...pts.map(p => p[0])) - 95;
  let maxX = Math.max(...pts.map(p => p[0])) + 95;
  let minY = Math.min(...pts.map(p => p[1])) - 75;
  let maxY = Math.max(...pts.map(p => p[1])) + 75;

  const svg = document.getElementById("plot-svg");
  const rect = svg ? svg.getBoundingClientRect() : { width: 720, height: 460 };
  const targetAR = (rect.width > 50 && rect.height > 50) ? (rect.width / rect.height) : (720 / 460);

  let w = Math.max(360, maxX - minX);
  let h = Math.max(260, maxY - minY);
  if (w / h < targetAR) {
    const newW = h * targetAR;
    minX -= (newW - w) / 2;
    w = newW;
  } else {
    const newH = w / targetAR;
    minY -= (newH - h) / 2;
    h = newH;
  }
  plotVB = { x: minX, y: minY, w, h };
}

function applyPlotViewBox() {
  const svg = document.getElementById("plot-svg");
  if (svg) svg.setAttribute("viewBox", `${plotVB.x.toFixed(1)} ${plotVB.y.toFixed(1)} ${plotVB.w.toFixed(1)} ${plotVB.h.toFixed(1)}`);
}

function updateBlenderStatusBadge() {
  const el = document.getElementById("blender-status");
  const banner = document.getElementById("work-banner");
  const wSpin = document.getElementById("work-spinner");
  const wText = document.getElementById("work-text");
  const wBarWrap = document.getElementById("work-bar-wrap");
  const wBar = document.getElementById("work-bar");
  const wCopy = document.getElementById("work-copy-btn");
  if (!el || !currentShot) return;
  const cs = currentShot.calibration_status || "";
  const msg = currentShot.calibration_message || "";
  const prog = Number(currentShot.calibration_progress || 15);
  const isAnalyzing = currentShot.status === "analyzing";

  if (banner) {
    if (isAnalyzing) {
      banner.style.display = "flex";
      banner.style.background = "#1a1330";
      banner.style.borderBottomColor = "#a855f7";
      banner.style.color = "#e9d5ff";
      if (wSpin) wSpin.style.display = "none";
      if (wBarWrap) wBarWrap.style.display = "none";
      if (wCopy) {
        wCopy.style.display = "inline-block";
        wCopy.onclick = async () => {
          try { await navigator.clipboard.writeText("Analiza el estudio de luz pendiente"); toast("Copiado: Analiza el estudio de luz pendiente"); } catch (_) {}
        };
      }
      wText.textContent = "📋 ESPERANDO EN ANTIGRAVITY — Pega 'Analiza el estudio de luz pendiente' en el chat. La web se actualizará sola al terminar.";
    } else if (cs === "calibrating") {
      banner.style.display = "flex";
      banner.style.background = "#1e1b0d";
      banner.style.borderBottomColor = "#f59e0b";
      banner.style.color = "#fde68a";
      if (wSpin) wSpin.style.display = "inline-block";
      if (wBarWrap) wBarWrap.style.display = "block";
      if (wCopy) wCopy.style.display = "none";
      wText.textContent = `⏳ ${msg || "TRABAJANDO EN BLENDER — Renderizando y calibrando..."}`;
      wBar.style.width = `${Math.max(10, Math.min(98, prog))}%`;
    } else if (cs === "reviewing") {
      banner.style.display = "flex";
      banner.style.background = "#1a1330";
      banner.style.borderBottomColor = "#a855f7";
      banner.style.color = "#e9d5ff";
      if (wSpin) wSpin.style.display = "none";
      if (wBarWrap) wBarWrap.style.display = "none";
      if (wCopy) {
        wCopy.style.display = "inline-block";
        wCopy.onclick = async () => {
          try { await navigator.clipboard.writeText("Verifica y calibra el render en Blender"); toast("Copiado: Verifica y calibra el render en Blender"); } catch (_) {}
        };
      }
      wText.textContent = `📋 ${msg || "Render listo — Pega 'Verifica y calibra el render en Blender' en Antigravity para revisar visualmente e iterar."}`;
    } else {
      banner.style.display = "none";
    }
  }

  if (cs === "calibrating") {
    el.textContent = msg ? `⏳ ${msg}` : "⏳ Trabajando en Blender...";
    el.style.borderColor = "#f59e0b";
    el.style.color = "#fcd34d";
    el.style.background = "#2a1f0a";
    startPollingForCalibration(currentShot.id);
  } else if (cs === "reviewing") {
    el.textContent = "📋 Listo para revisar en Antigravity";
    el.title = msg;
    el.style.borderColor = "#a855f7";
    el.style.color = "#d8b4fe";
    el.style.background = "#1e1233";
    startPollingForCalibration(currentShot.id);
  } else if (cs === "pass") {
    el.textContent = msg ? `✅ ${msg}` : "✅ Escena lista (≥95% verificada)";
    el.title = msg || "Calibrada y verificada visualmente";
    el.style.borderColor = "#22c55e";
    el.style.color = "#86efac";
    el.style.background = "#0a2614";
    stopCalibPolling();
  } else if (cs === "warning") {
    el.textContent = msg ? `⚠️ ${msg}` : "⚠️ Revisión pendiente";
    el.title = msg || "Revisa los parámetros";
    el.style.borderColor = "#f59e0b";
    el.style.color = "#fde68a";
    el.style.background = "#2a1f0a";
    stopCalibPolling();
  } else if (cs === "sent") {
    el.textContent = "📦 En Blender";
    el.title = msg;
    el.style.borderColor = "#38bdf8";
    el.style.color = "#7dd3fc";
    el.style.background = "#0c2233";
    stopCalibPolling();
  } else if (cs === "error") {
    el.textContent = "❌ Error Blender";
    el.title = msg;
    el.style.borderColor = "#ef4444";
    el.style.color = "#fca5a5";
    el.style.background = "#2a0e0e";
    stopCalibPolling();
  } else {
    el.textContent = "⚪ Sin enviar";
    el.title = "Aún no enviado a Blender";
    el.style.borderColor = "";
    el.style.color = "";
    el.style.background = "";
    stopCalibPolling();
  }
}

let calibPollTimer = null;
function startPollingForCalibration(shotId) {
  if (calibPollTimer) return;
  calibPollTimer = setInterval(async () => {
    try {
      const r = await fetch("/api/shots");
      const d = await r.json();
      const updated = (d.shots || []).find(s => s.id === shotId);
      if (!updated) return;
      if (updated.calibration_status === "pass" || updated.calibration_status === "warning" || updated.calibration_status === "error") {
        stopCalibPolling();
        shots = d.shots;
        baselineShots[updated.id] = JSON.stringify(updated);
        loadShot(updated);
        toast(updated.calibration_status === "pass"
          ? `✅ ${updated.calibration_message || "Escena lista y verificada!"}`
          : `${updated.calibration_message || "Calibración finalizada"}`, updated.calibration_status === "error");
      } else if (
        updated.calibration_status !== currentShot.calibration_status ||
        updated.calibration_message !== currentShot.calibration_message ||
        updated.calibration_progress !== currentShot.calibration_progress
      ) {
        currentShot.calibration_status = updated.calibration_status;
        currentShot.calibration_message = updated.calibration_message;
        currentShot.calibration_progress = updated.calibration_progress;
        updateBlenderStatusBadge();
      }
    } catch (_) {}
  }, 1500);
}
function stopCalibPolling() {
  if (calibPollTimer) { clearInterval(calibPollTimer); calibPollTimer = null; }
}

function renderAll() {
  updatePendingOverlay();
  updateBlenderStatusBadge();
  renderPins();
  renderPhysicsStats();
  renderPlot();
  renderElevation();
  renderPills();
  renderInspector();
  renderHistory();
}

function renderPins() {
  const layer = document.getElementById("pins-layer");
  const cap = document.getElementById("pin-caption");
  layer.innerHTML = "";
  if (cap) cap.style.display = "none";
  if (!document.getElementById("tog-pins").checked) return;

  const validPins = (currentShot.pins || []).filter(p => p.id !== "subject");
  validPins.forEach((p, idx) => {
    const isBg = p.id === "bg";
    const isMod = (currentShot.modifiers || []).some(m => m.id === p.id) || p.id === "negfill";
    const isObj = isBg || isMod;
    // Strict 2-color system: Amber = Light, Purple = Object / Background / Modifier
    const bgColor = isObj ? "#8b5cf6" : "#f59e0b";
    const textColor = isObj ? "#ffffff" : "#000000";
    const kindLabel = isObj ? "OBJETO / FONDO" : "LUZ";

    const btn = document.createElement("button");
    btn.className = "pin";
    btn.textContent = idx + 1;
    btn.title = `[${kindLabel}] ${p.label}`;
    btn.style.left = p.x + "%";
    btn.style.top = p.y + "%";
    btn.style.background = bgColor;
    btn.style.color = textColor;

    const showCap = () => {
      if (!cap) return;
      cap.innerHTML = `<strong style="color:${bgColor}">#${idx + 1} ${kindLabel}:</strong> ${p.label}`;
      cap.style.display = "block";
    };
    btn.onmouseenter = showCap;
    btn.onmouseleave = () => { if (cap) cap.style.display = "none"; };
    btn.onclick = () => {
      if (isBg) selectedRef = { kind: "bg", id: "bg" };
      else if (isMod) selectedRef = { kind: "modifier", id: p.id };
      else selectedRef = { kind: "light", id: p.id };
      renderAll();
      showCap();
    };
    layer.appendChild(btn);
  });
}

function renderPhysicsStats() {
  const subj = currentShot.subject;
  const cam = currentShot.camera;
  const bg = currentShot.background;
  const key = (currentShot.lights || []).find(l => l.role === "key") || (currentShot.lights || [])[0];

  if (key) {
    const d = dist3D(key, subj);
    const dxy = dist2D(key, subj);
    const theta = angularSizeDeg(key.width, d);
    const elevDeg = (Math.atan2((key.z || 0) - (subj.z || 0), Math.max(0.05, dxy)) * 180) / Math.PI;
    const azDeg = (Math.atan2(Math.abs((key.x || 0) - (subj.x || 0)), Math.max(0.05, (subj.y || 0) - (key.y || 0))) * 180) / Math.PI;
    document.getElementById("stat-theta").textContent = `θ = ${theta.toFixed(1)}°`;
    document.getElementById("stat-quality").textContent = qualityFromTheta(theta);
    const elStat = document.getElementById("stat-elev");
    if (elStat) elStat.textContent = `Key Z=${(key.z||0).toFixed(2)}m · Elev. φ=${elevDeg.toFixed(0)}° · Azimut=${azDeg.toFixed(0)}°`;
  } else {
    document.getElementById("stat-theta").textContent = "—";
    document.getElementById("stat-quality").textContent = "—";
  }

  const fEff = cam.focal_mm / Math.max(cam.anamorphic_squeeze || 1, 0.1);
  const hfovRad = 2 * Math.atan(cam.sensor_width_mm / (2 * fEff));
  const hfovDeg = (hfovRad * 180) / Math.PI;
  const dCamBg = Math.max(0.2, (bg?.y ?? 1.5) - cam.y);
  const bgVisW = 2 * dCamBg * Math.tan(hfovRad / 2);

  document.getElementById("stat-hfov").textContent = `${hfovDeg.toFixed(1)}°`;
  document.getElementById("stat-bgw").textContent = `${bgVisW.toFixed(2)} m`;
}

function renderPlot() {
  const svg = document.getElementById("plot-svg");
  applyPlotViewBox();
  svg.innerHTML = "";

  const defs = svgEl("defs", {}, svg);
  const fovGrad = svgEl("linearGradient", { id: "g-fov", x1: "0%", y1: "100%", x2: "0%", y2: "0%" }, defs);
  svgEl("stop", { offset: "0%", "stop-color": "#38bdf8", "stop-opacity": "0.24" }, fovGrad);
  svgEl("stop", { offset: "100%", "stop-color": "#38bdf8", "stop-opacity": "0.03" }, fovGrad);

  // Dynamic infinite metric grid covering current pan/zoom viewBox
  const gGrid = svgEl("g", {}, svg);
  const mMinX = Math.floor((plotVB.x - OX) / PX) - 1;
  const mMaxX = Math.ceil((plotVB.x + plotVB.w - OX) / PX) + 1;
  const mMinY = Math.floor((OY - (plotVB.y + plotVB.h)) / PX) - 1;
  const mMaxY = Math.ceil((OY - plotVB.y) / PX) + 1;
  for (let mx = mMinX; mx <= mMaxX; mx++) {
    const x = m2sx(mx);
    svgEl("line", { x1: x, y1: plotVB.y, x2: x, y2: plotVB.y + plotVB.h, stroke: mx === 0 ? "#475569" : "#1e2430", "stroke-width": mx === 0 ? 1.1 : 0.8, "stroke-dasharray": mx === 0 ? "4 3" : "" }, gGrid);
    if (mx !== 0) {
      const t = svgEl("text", { x: x + 3, y: plotVB.y + 14, fill: "#64748b", "font-size": 10, "font-family": "monospace" }, gGrid);
      t.textContent = (mx > 0 ? "+" : "") + mx + "m";
    }
  }
  for (let my = mMinY; my <= mMaxY; my++) {
    const y = m2sy(my);
    svgEl("line", { x1: plotVB.x, y1: y, x2: plotVB.x + plotVB.w, y2: y, stroke: my === 0 ? "#475569" : "#1e2430", "stroke-width": my === 0 ? 1.1 : 0.8, "stroke-dasharray": my === 0 ? "4 3" : "" }, gGrid);
    if (my !== 0) {
      const t = svgEl("text", { x: plotVB.x + 6, y: y - 4, fill: "#64748b", "font-size": 10, "font-family": "monospace" }, gGrid);
      t.textContent = (my > 0 ? "+" : "") + my + "m";
    }
  }

  if (currentShot.status === "pending" || currentShot.status === "analyzing") {
    return;
  }

  // Physical Room Enclosure (Walls + Window Opening)
  const room = currentShot.room;
  if (room) {
    const rx0 = m2sx((room.center_x || 0) - room.width / 2);
    const rx1 = m2sx((room.center_x || 0) + room.width / 2);
    const ryTop = m2sy((room.center_y || 0) + room.depth / 2);
    const ryBot = m2sy((room.center_y || 0) - room.depth / 2);
    const gRoom = svgEl("g", {}, svg);
    svgEl("rect", {
      x: rx0, y: ryTop, width: rx1 - rx0, height: ryBot - ryTop,
      fill: "#1e293b", "fill-opacity": "0.22", stroke: "#64748b", "stroke-width": 2.4
    }, gRoom);
    const rLbl = svgEl("text", { x: rx0 + 6, y: ryBot - 6, fill: "#94a3b8", "font-size": 9, "font-family": "monospace" }, gRoom);
    rLbl.textContent = `HABITACIÓN ${room.width}×${room.depth}×${room.height}m (Rebote GI)`;

    if (room.window && room.window.wall) {
      if (room.window.wall === "back") {
        const wx0 = m2sx((room.window.x || 0) - (room.window.width || 1.8) / 2);
        const wx1 = m2sx((room.window.x || 0) + (room.window.width || 1.8) / 2);
        svgEl("line", { x1: wx0, y1: ryTop, x2: wx1, y2: ryTop, stroke: "#0c0e12", "stroke-width": 6 }, gRoom);
        svgEl("line", { x1: wx0, y1: ryTop, x2: wx1, y2: ryTop, stroke: "#38bdf8", "stroke-width": 3.2, "stroke-dasharray": "5 3" }, gRoom);
        const wLbl = svgEl("text", {
          x: (wx0 + wx1) / 2, y: ryTop - 8, "text-anchor": "middle",
          fill: "#38bdf8", "font-size": 9.5, "font-weight": 700
        }, gRoom);
        wLbl.textContent = `VENTANA TRASERA ${room.window.width}m`;
      } else {
        const wx = room.window.wall === "right" ? rx1 : rx0;
        const wy0 = m2sy((room.window.y || 0) + (room.window.width || 1.2) / 2);
        const wy1 = m2sy((room.window.y || 0) - (room.window.width || 1.2) / 2);
        svgEl("line", { x1: wx, y1: wy0, x2: wx, y2: wy1, stroke: "#0c0e12", "stroke-width": 5 }, gRoom);
        svgEl("line", { x1: wx, y1: wy0, x2: wx, y2: wy1, stroke: "#38bdf8", "stroke-width": 3, "stroke-dasharray": "4 2" }, gRoom);
        const wLbl = svgEl("text", {
          x: room.window.wall === "right" ? wx - 6 : wx + 6,
          y: (wy0 + wy1) / 2 + 3,
          "text-anchor": room.window.wall === "right" ? "end" : "start",
          fill: "#38bdf8", "font-size": 9, "font-weight": 700
        }, gRoom);
        wLbl.textContent = `VENTANA ${room.window.width}m`;
      }
    }
  }

  const subj = currentShot.subject;
  const cam = currentShot.camera;
  const bg = currentShot.background;
  const sx = m2sx(subj.x), sy = m2sy(subj.y);
  const cx = m2sx(cam.x), cy = m2sy(cam.y);

  if (document.getElementById("tog-beams").checked) {
    const gBeams = svgEl("g", {}, svg);
    (currentShot.lights || []).forEach(l => {
      if (l.enabled === false) return;
      const lx = m2sx(l.x), ly = m2sy(l.y);
      const ang = Math.atan2(sy - ly, sx - lx);
      const halfSpread = ((l.spread_deg || 50) * Math.PI) / 360;
      const len = Math.max(150, Math.hypot(sx - lx, sy - ly) * 1.45);
      const p1x = lx + Math.cos(ang - halfSpread * 0.65) * len;
      const p1y = ly + Math.sin(ang - halfSpread * 0.65) * len;
      const p2x = lx + Math.cos(ang + halfSpread * 0.65) * len;
      const p2y = ly + Math.sin(ang + halfSpread * 0.65) * len;
      svgEl("polygon", { points: `${lx},${ly} ${p1x},${p1y} ${p2x},${p2y}`, fill: l.color || "#f59e0b", "fill-opacity": l.role === "fill" ? "0.10" : "0.17" }, gBeams);
    });
  }

  if (document.getElementById("tog-fov").checked) {
    const gFov = svgEl("g", {}, svg);
    const fEff = cam.focal_mm / Math.max(cam.anamorphic_squeeze || 1, 0.1);
    const hfovRad = 2 * Math.atan(cam.sensor_width_mm / (2 * fEff));
    const camAng = Math.atan2(sy - cy, sx - cx);
    const dBgPx = Math.max(120, Math.hypot(sx - cx, sy - cy) + ((bg?.y ?? 1.5) - subj.y) * PX);
    const halfW = dBgPx * Math.tan(hfovRad / 2);
    const midX = cx + Math.cos(camAng) * dBgPx;
    const midY = cy + Math.sin(camAng) * dBgPx;
    const perpX = -Math.sin(camAng) * halfW;
    const perpY = Math.cos(camAng) * halfW;
    svgEl("polygon", { points: `${cx},${cy} ${midX + perpX},${midY + perpY} ${midX - perpX},${midY - perpY}`, fill: "url(#g-fov)", stroke: "#38bdf8", "stroke-width": 1.1, "stroke-dasharray": "5 4" }, gFov);
  }

  if (document.getElementById("tog-dist").checked) {
    const gDist = svgEl("g", {}, svg);
    const drawDist = (x1, y1, x2, y2, label, color) => {
      svgEl("line", { x1, y1, x2, y2, stroke: color, "stroke-width": 1, "stroke-dasharray": "3 3", opacity: 0.85 }, gDist);
      const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
      svgEl("rect", { x: mx - 22, y: my - 8, width: 44, height: 15, rx: 4, fill: "#10131a", stroke: "#252b38", "stroke-width": 0.9 }, gDist);
      const t = svgEl("text", { x: mx, y: my + 3, "text-anchor": "middle", fill: color, "font-size": 9.5, "font-family": "monospace" }, gDist);
      t.textContent = label;
    };
    drawDist(cx, cy, sx, sy, `${dist2D(cam, subj).toFixed(2)}m`, "#38bdf8");
    if (bg) drawDist(sx, sy, m2sx(bg.x), m2sy(bg.y), `${Math.abs(bg.y - subj.y).toFixed(2)}m`, "#a78bfa");
    (currentShot.lights || []).forEach(l => drawDist(m2sx(l.x), m2sy(l.y), sx, sy, `${dist3D(l, subj).toFixed(2)}m`, l.color || "#f59e0b"));
    (currentShot.modifiers || []).forEach(m => drawDist(m2sx(m.x), m2sy(m.y), sx, sy, `${dist2D(m, subj).toFixed(2)}m`, "#94a3b8"));
  }

  if (bg) {
    const bx = m2sx(bg.x), by = m2sy(bg.y);
    const bw = (bg.width || 6) * PX;
    const bd = Math.max(12, (bg.depth || 0.35) * PX);
    const ang = bg.angle_deg || 0;
    const coincidesWithBackWin = room && room.window && room.window.wall === "back" && Math.abs(bg.y - ((room.center_y || 0) + room.depth / 2)) < 0.35;
    if (!bg.skip_wall && !coincidesWithBackWin) {
      const gBg = svgEl("g", { class: "draggable", "data-kind": "bg", "data-id": "bg", transform: `translate(${bx},${by}) rotate(${-ang})` }, svg);
      svgEl("rect", { x: -bw / 2, y: -bd, width: bw, height: bd, rx: 3, fill: "#5c4033", stroke: "#a78bfa", "stroke-width": 1.6 }, gBg);
      const lbl = svgEl("text", { x: 0, y: -bd - 6, "text-anchor": "middle", fill: "#e2e8f0", "font-size": 10.5, "font-weight": 700 }, gBg);
      lbl.textContent = `${bg.name}${ang ? ` (${ang > 0 ? "+" : ""}${ang}°)` : ""}`;
    }
    // Background props (silhouettes / set blocks)
    (bg.props || []).forEach(pp => {
      const px = m2sx(pp.x || 0), py = m2sy(pp.y ?? (bg.y - 0.4));
      const pw = Math.max(6, (pp.width || 0.4) * PX), pd = Math.max(6, (pp.depth || 0.3) * PX);
      svgEl("rect", { x: px - pw / 2, y: py - pd / 2, width: pw, height: pd, rx: 2, fill: "#475569", "fill-opacity": "0.55", stroke: "#94a3b8", "stroke-width": 0.9 }, svg);
    });
    // Background practicals (emissive tubes, lamps, panels)
    (bg.practicals || []).forEach(pr => {
      const px = m2sx(pr.x || 0), py = m2sy(pr.y ?? (bg.y - 0.08));
      const pw = Math.max(10, (pr.width || 0.4) * PX), pd = Math.max(5, (pr.depth || 0.08) * PX);
      const col = pr.color_hex || "#fde68a";
      svgEl("rect", { x: px - pw / 2, y: py - pd / 2, width: pw, height: pd, rx: 2, fill: col, stroke: "#fff", "stroke-width": 1.1, opacity: "0.95" }, svg);
    });
  }

  const gSubj = svgEl("g", { class: "draggable", "data-kind": "subject", "data-id": "subject" }, svg);
  svgEl("ellipse", { cx: sx, cy: sy, rx: 16, ry: 9, transform: `rotate(${(subj.yaw_deg || 0) - 10} ${sx} ${sy})`, fill: "#1e5666", stroke: "#fff", "stroke-width": 1.3 }, gSubj);
  svgEl("circle", { cx: sx, cy: sy, r: 8, fill: "#e8beac", stroke: "#fff", "stroke-width": 1.3 }, gSubj);
  const noseRad = ((90 - (subj.yaw_deg || 0)) * Math.PI) / 180;
  svgEl("line", { x1: sx, y1: sy + 6, x2: sx + Math.cos(noseRad) * 14, y2: sy + Math.sin(noseRad) * 14, stroke: "#fff", "stroke-width": 1.8, "stroke-linecap": "round" }, gSubj);
  const sLbl = svgEl("text", { x: sx, y: sy - 16, "text-anchor": "middle", fill: "#fff", "font-size": 10.5, "font-weight": 700 }, gSubj);
  sLbl.textContent = "SUJETO";

  const camYawDeg = (Math.atan2(sy - cy, sx - cx) * 180) / Math.PI + 90;
  const gCam = svgEl("g", { class: "draggable", "data-kind": "camera", "data-id": "camera", transform: `translate(${cx},${cy})` }, svg);
  const gCamRot = svgEl("g", { transform: `rotate(${camYawDeg})` }, gCam);
  svgEl("rect", { x: -12, y: -4, width: 24, height: 16, rx: 3, fill: "#0284c7", stroke: "#e0f2fe", "stroke-width": 1.4 }, gCamRot);
  svgEl("polygon", { points: "-6,-4 6,-4 9,-11 -9,-11", fill: "#38bdf8", stroke: "#e0f2fe", "stroke-width": 1.1 }, gCamRot);
  const cLbl = svgEl("text", { x: 0, y: 27, "text-anchor": "middle", fill: "#38bdf8", "font-size": 10.5, "font-weight": 700 }, gCam);
  cLbl.textContent = `CÁMARA (${cam.focal_mm}mm · T${cam.t_stop})`;

  (currentShot.lights || []).forEach(l => {
    const lx = m2sx(l.x), ly = m2sy(l.y);
    const isOff = l.enabled === false;
    const angDeg = (Math.atan2(sy - ly, sx - lx) * 180) / Math.PI;
    const gL = svgEl("g", { class: "draggable", "data-kind": "light", "data-id": l.id, transform: `translate(${lx},${ly})`, opacity: isOff ? "0.32" : "1" }, svg);
    const gRot = svgEl("g", { transform: `rotate(${angDeg})` }, gL);
    const hPx = Math.max(16, Math.min(72, (l.width || 1) * PX));
    svgEl("rect", { x: -7, y: -hPx / 2, width: 12, height: hPx, rx: 3, fill: isOff ? "#334155" : (l.color || "#f59e0b"), stroke: "#fef3c7", "stroke-width": 1.4, "stroke-dasharray": isOff ? "3 2" : "" }, gRot);
    svgEl("line", { x1: 5, y1: -hPx / 2, x2: 5, y2: hPx / 2, stroke: "#ffffff", "stroke-width": 2.2 }, gRot);

    const theta = angularSizeDeg(l.width, dist3D(l, subj));
    const t = svgEl("text", { x: 0, y: hPx / 2 + 15, "text-anchor": "middle", fill: isOff ? "#64748b" : (l.color || "#f59e0b"), "font-size": 10, "font-weight": 700 }, gL);
    t.textContent = `${l.name.split("—")[0].trim()}${isOff ? " [OFF]" : ` (${l.kelvin}K · θ=${theta.toFixed(0)}°)`}`;
  });

  (currentShot.modifiers || []).forEach(m => {
    const mx = m2sx(m.x), my = m2sy(m.y);
    const isOff = m.enabled === false;
    const angDeg = (Math.atan2(sy - my, sx - mx) * 180) / Math.PI;
    const gM = svgEl("g", { class: "draggable", "data-kind": "modifier", "data-id": m.id, transform: `translate(${mx},${my})`, opacity: isOff ? "0.32" : "1" }, svg);
    const gRot = svgEl("g", { transform: `rotate(${angDeg})` }, gM);
    const hPx = Math.max(24, Math.min(76, (m.width || 2) * PX * 0.55));
    svgEl("rect", { x: -4, y: -hPx / 2, width: 8, height: hPx, rx: 2, fill: "#18181b", stroke: "#cbd5e1", "stroke-width": 1.6, "stroke-dasharray": isOff ? "3 2" : "" }, gRot);
    const t = svgEl("text", { x: 0, y: hPx / 2 + 15, "text-anchor": "middle", fill: isOff ? "#64748b" : "#cbd5e1", "font-size": 10, "font-weight": 700 }, gM);
    t.textContent = `${m.name}${isOff ? " [OFF]" : ""}`;
  });

  const selObj = getSelectedObj();
  if (selObj) {
    svgEl("circle", { cx: m2sx(selObj.x || 0), cy: m2sy(selObj.y || 0), r: 28, fill: "none", stroke: "#38bdf8", "stroke-width": 1.8, class: "sel-ring" }, svg);
  }

  const gScale = svgEl("g", { transform: `translate(${plotVB.x + plotVB.w - PX - 18}, ${plotVB.y + plotVB.h - 18})` }, svg);
  svgEl("line", { x1: 0, y1: 0, x2: PX, y2: 0, stroke: "#e2e8f0", "stroke-width": 1.8 }, gScale);
  svgEl("line", { x1: 0, y1: -5, x2: 0, y2: 5, stroke: "#e2e8f0", "stroke-width": 1.5 }, gScale);
  svgEl("line", { x1: PX, y1: -5, x2: PX, y2: 5, stroke: "#e2e8f0", "stroke-width": 1.5 }, gScale);
  const scT = svgEl("text", { x: PX / 2, y: -7, "text-anchor": "middle", fill: "#94a3b8", "font-size": 10, "font-family": "monospace" }, gScale);
  scT.textContent = "1.0 m";
}

// =============================================================================
// Elevation View (Vista de Alzado Frontal X vs Altura Z en metros)
// =============================================================================
function ex2sx(mx) { return E_OX + mx * E_PX_X; }
function ez2sy(mz) { return E_FLOOR_Y - mz * E_PX_Z; }
function esy2z(sy) { return Math.max(0.1, Math.min(5.2, Math.round(((E_FLOOR_Y - sy) / E_PX_Z) * 20) / 20)); }

function renderElevation() {
  const svg = document.getElementById("elev-svg");
  if (!svg || !currentShot) return;
  svg.innerHTML = "";

  // Horizontal height grid (0m..5m)
  for (let z = 0; z <= 5; z++) {
    const y = ez2sy(z);
    svgEl("line", { x1: 0, y1: y, x2: 720, y2: y, stroke: z === 0 ? "#64748b" : "#1e2430", "stroke-width": z === 0 ? 1.5 : 0.7 }, svg);
    const t = svgEl("text", { x: 6, y: y - 3, fill: "#64748b", "font-size": 9.5, "font-family": "monospace" }, svg);
    t.textContent = `Z=${z}m`;
  }
  // Vertical X axis
  svgEl("line", { x1: E_OX, y1: 0, x2: E_OX, y2: 165, stroke: "#334155", "stroke-width": 0.9, "stroke-dasharray": "3 3" }, svg);

  if (currentShot.status === "pending" || currentShot.status === "analyzing") {
    return;
  }

  // Room outline in Elevation (X vs Z)
  const room = currentShot.room;
  if (room) {
    const rx0 = ex2sx((room.center_x || 0) - room.width / 2);
    const rx1 = ex2sx((room.center_x || 0) + room.width / 2);
    const rzTop = ez2sy(room.height || 2.9);
    svgEl("rect", {
      x: rx0, y: rzTop, width: rx1 - rx0, height: E_FLOOR_Y - rzTop,
      fill: "#1e293b", "fill-opacity": "0.22", stroke: "#64748b", "stroke-width": 1.8
    }, svg);
    const cLbl = svgEl("text", { x: (rx0 + rx1) / 2, y: rzTop - 4, "text-anchor": "middle", fill: "#94a3b8", "font-size": 8.5, "font-family": "monospace" }, svg);
    cLbl.textContent = `Techo Z=${room.height}m`;

    if (room.window && room.window.wall) {
      const wz0 = ez2sy(room.window.top_z || 2.3);
      const wz1 = ez2sy(room.window.sill_z || 0.9);
      if (room.window.wall === "back") {
        const wx0 = ex2sx((room.window.x || 0) - (room.window.width || 1.8) / 2);
        const wx1 = ex2sx((room.window.x || 0) + (room.window.width || 1.8) / 2);
        svgEl("rect", {
          x: wx0, y: wz0, width: wx1 - wx0, height: wz1 - wz0,
          fill: "#38bdf8", "fill-opacity": "0.14", stroke: "#38bdf8", "stroke-width": 1.8, "stroke-dasharray": "4 2"
        }, svg);
      } else {
        const wx = room.window.wall === "right" ? rx1 : rx0;
        svgEl("line", { x1: wx, y1: wz0, x2: wx, y2: wz1, stroke: "#0c0e12", "stroke-width": 4.5 }, svg);
        svgEl("line", { x1: wx, y1: wz0, x2: wx, y2: wz1, stroke: "#38bdf8", "stroke-width": 2.6, "stroke-dasharray": "3 2" }, svg);
      }
    }
  }
  // Background practicals in Elevation Z
  ((currentShot.background && currentShot.background.practicals) || []).forEach(pr => {
    const px = ex2sx(pr.x || 0), pz = ez2sy(pr.z || 1.3);
    const pw = Math.max(8, (pr.width || 0.4) * E_PX_X), ph = Math.max(4, (pr.height || 0.12) * E_PX_Z);
    svgEl("rect", { x: px - pw / 2, y: pz - ph / 2, width: pw, height: ph, rx: 1.5, fill: pr.color_hex || "#fde68a", stroke: "#fff", "stroke-width": 0.9 }, svg);
  });

  const subj = currentShot.subject;
  const sx = ex2sx(subj.x || 0), sz = ez2sy(subj.z || 1.1);

  // Subject silhouette
  svgEl("line", { x1: sx, y1: E_FLOOR_Y, x2: sx, y2: sz + 6, stroke: "#1e5666", "stroke-width": 10, "stroke-linecap": "round" }, svg);
  svgEl("circle", { cx: sx, cy: sz, r: 6, fill: "#e8beac", stroke: "#fff", "stroke-width": 1.2 }, svg);

  // Camera height marker
  const cam = currentShot.camera;
  const cx = ex2sx(cam.x || 0), cz = ez2sy(cam.z || 1.1);
  svgEl("rect", { x: cx - 7, y: cz - 4, width: 14, height: 8, rx: 2, fill: "#0284c7", stroke: "#e0f2fe", "stroke-width": 1 }, svg);

  // Negative fill markers
  (currentShot.modifiers || []).forEach(m => {
    const mx = ex2sx(m.x || 0), mz = ez2sy(m.z || 1.3);
    const mh = (m.height || 2.0) * E_PX_Z;
    const isOff = m.enabled === false;
    const gM = svgEl("g", { class: "draggable", "data-kind": "modifier", "data-id": m.id, opacity: isOff ? "0.32" : "1" }, svg);
    svgEl("rect", { x: mx - 3, y: mz - mh / 2, width: 6, height: mh, rx: 1.5, fill: "#18181b", stroke: "#cbd5e1", "stroke-width": 1.3 }, gM);
  });

  // Lights in Elevation + Pitch Rays
  (currentShot.lights || []).forEach(l => {
    const lx = ex2sx(l.x || 0), lz = ez2sy(l.z || 2.0);
    const isOff = l.enabled === false;
    const dxy = dist2D(l, subj);
    const elevDeg = (Math.atan2((l.z || 0) - (subj.z || 0), Math.max(0.05, dxy)) * 180) / Math.PI;
    if (!isOff) {
      svgEl("line", { x1: lx, y1: lz, x2: sx, y2: sz, stroke: l.color || "#f59e0b", "stroke-width": 1.2, "stroke-dasharray": "4 3", opacity: 0.75 }, svg);
    }
    const gL = svgEl("g", { class: "draggable", "data-kind": "light", "data-id": l.id, opacity: isOff ? "0.32" : "1" }, svg);
    svgEl("circle", { cx: lx, cy: lz, r: 7, fill: isOff ? "#334155" : (l.color || "#f59e0b"), stroke: "#fff", "stroke-width": 1.3 }, gL);
    const t = svgEl("text", { x: lx, y: lz - 10, "text-anchor": "middle", fill: isOff ? "#64748b" : (l.color || "#f59e0b"), "font-size": 9, "font-weight": 700, "font-family": "monospace" }, gL);
    t.textContent = `Z=${(l.z||0).toFixed(2)}m (φ=${elevDeg.toFixed(0)}°)`;
  });
}

function bindElevationDrag() {
  const svg = document.getElementById("elev-svg");
  if (!svg) return;
  function pt(evt) {
    const p = svg.createSVGPoint();
    p.x = evt.clientX; p.y = evt.clientY;
    return p.matrixTransform(svg.getScreenCTM().inverse());
  }
  svg.addEventListener("pointerdown", evt => {
    const target = evt.target.closest(".draggable");
    if (!target) return;
    pushUndo();
    selectedRef = { kind: target.dataset.kind, id: target.dataset.id };
    elevDragState = { kind: target.dataset.kind, id: target.dataset.id };
    svg.setPointerCapture(evt.pointerId);
    renderAll();
  });
  svg.addEventListener("pointermove", evt => {
    if (!elevDragState) return;
    const p = pt(evt);
    const obj = getSelectedObj();
    if (!obj) return;
    obj.z = esy2z(p.y);
    renderPhysicsStats();
    renderPlot();
    renderElevation();
    renderInspector();
  });
  svg.addEventListener("pointerup", () => {
    if (elevDragState) { elevDragState = null; saveCurrentShotSilent(); }
  });
}

function getSelectedObj() {
  if (!currentShot) return null;
  if (selectedRef.kind === "camera") return currentShot.camera;
  if (selectedRef.kind === "subject") return currentShot.subject;
  if (selectedRef.kind === "bg") return currentShot.background;
  if (selectedRef.kind === "light") return (currentShot.lights || []).find(l => l.id === selectedRef.id);
  if (selectedRef.kind === "modifier") return (currentShot.modifiers || []).find(m => m.id === selectedRef.id);
  return null;
}

function renderPills() {
  const row = document.getElementById("pill-row");
  const items = [
    ...(currentShot.lights || []).map(l => ({ kind: "light", id: l.id, label: l.name, off: l.enabled === false })),
    ...(currentShot.modifiers || []).map(m => ({ kind: "modifier", id: m.id, label: m.name, off: m.enabled === false })),
    { kind: "camera", id: "camera", label: "Cámara", off: false },
    { kind: "subject", id: "subject", label: "Sujeto", off: false },
    { kind: "bg", id: "bg", label: "Fondo", off: false }
  ];
  row.innerHTML = "";
  items.forEach(it => {
    const b = document.createElement("button");
    b.className = "pill" + (selectedRef.kind === it.kind && selectedRef.id === it.id ? " active" : "");
    b.textContent = it.off ? `${it.label} (OFF)` : it.label;
    if (it.off) { b.style.opacity = "0.55"; b.style.textDecoration = "line-through"; }
    b.onclick = () => { selectedRef = { kind: it.kind, id: it.id }; renderAll(); };
    row.appendChild(b);
  });
}

function makeField(label, inputEl, spanClass = "") {
  const d = document.createElement("div");
  d.className = "field" + (spanClass ? " " + spanClass : "");
  const l = document.createElement("label");
  l.innerHTML = label;
  d.appendChild(l);
  d.appendChild(inputEl);
  return d;
}

function numInput(val, step, onChange) {
  const i = document.createElement("input");
  i.type = "number";
  i.step = step;
  i.value = val;
  i.oninput = () => { const v = parseFloat(i.value); if (!isNaN(v)) { onChange(v); renderPhysicsStats(); renderPlot(); renderElevation(); updateSummary(); } };
  return i;
}

function updateSummary() {
  const obj = getSelectedObj();
  const sum = document.getElementById("selected-summary");
  if (!obj) { sum.textContent = ""; return; }
  if (selectedRef.kind === "light") {
    const d = dist3D(obj, currentShot.subject);
    const th = angularSizeDeg(obj.width, d);
    sum.textContent = `D=${d.toFixed(2)}m · θ=${th.toFixed(1)}° (${qualityFromTheta(th)}) · ${obj.kelvin}K · ${obj.watts}W`;
  } else if (selectedRef.kind === "camera") {
    sum.textContent = `D=${dist2D(obj, currentShot.subject).toFixed(2)}m · ${obj.focal_mm}mm (${obj.anamorphic_squeeze}x) · T${obj.t_stop}`;
  } else {
    sum.textContent = `XYZ = (${(obj.x||0).toFixed(2)}, ${(obj.y||0).toFixed(2)}, ${(obj.z||0).toFixed(2)}) m`;
  }
}

function renderInspector() {
  const grid = document.getElementById("fields-grid");
  const delBtn = document.getElementById("btn-delete-item");
  const togBtn = document.getElementById("btn-toggle-item");
  grid.innerHTML = "";
  const obj = getSelectedObj();
  if (!obj) return;
  updateSummary();

  const isLightOrMod = selectedRef.kind === "light" || selectedRef.kind === "modifier";
  delBtn.style.display = isLightOrMod ? "" : "none";
  togBtn.style.display = isLightOrMod ? "" : "none";
  if (isLightOrMod) {
    const isOff = obj.enabled === false;
    togBtn.textContent = isOff ? "Activar" : "Desactivar";
    togBtn.style.borderColor = isOff ? "#22c55e" : "#f59e0b";
    togBtn.style.color = isOff ? "#86efac" : "#fcd34d";
  }

  const nameIn = document.createElement("input");
  nameIn.type = "text";
  nameIn.value = obj.name || "";
  nameIn.oninput = () => { obj.name = nameIn.value; renderPills(); renderPlot(); };
  grid.appendChild(makeField("Nombre", nameIn, "span-full"));

  grid.appendChild(makeField("X (m)", numInput(obj.x ?? 0, 0.05, v => obj.x = v)));
  grid.appendChild(makeField("Y (m)", numInput(obj.y ?? 0, 0.05, v => obj.y = v)));
  if ("z" in obj) grid.appendChild(makeField("Altura Z (m)", numInput(obj.z ?? 1.5, 0.05, v => obj.z = v)));

  if (selectedRef.kind === "light") {
    grid.appendChild(makeField("Ancho Emisor W (m)", numInput(obj.width, 0.05, v => obj.width = Math.max(0.05, v))));
    grid.appendChild(makeField("Alto Emisor H (m)", numInput(obj.height, 0.05, v => obj.height = Math.max(0.05, v))));
    grid.appendChild(makeField("Spread (°)", numInput(obj.spread_deg, 1, v => obj.spread_deg = Math.max(5, Math.min(180, v)))));
    grid.appendChild(makeField(`Kelvin <span class="kelvin-dot" style="background:${kelvinToHex(obj.kelvin)}"></span>`, numInput(obj.kelvin, 100, v => obj.kelvin = Math.max(1800, Math.min(12000, v)))));
    grid.appendChild(makeField("Potencia Blender (W)", numInput(obj.watts, 5, v => obj.watts = Math.max(1, v))));

    const gelWrap = document.createElement("div");
    gelWrap.style.display = "flex";
    gelWrap.style.gap = "6px";
    gelWrap.style.alignItems = "center";
    const gelIn = document.createElement("input");
    gelIn.type = "color";
    gelIn.value = obj.gel_color || "#ffffff";
    gelIn.style.width = "42px";
    gelIn.style.height = "28px";
    gelIn.style.padding = "2px";
    gelIn.oninput = () => { obj.gel_color = gelIn.value; renderPlot(); };
    const gelReset = document.createElement("button");
    gelReset.type = "button";
    gelReset.textContent = "Neutro";
    gelReset.style.fontSize = "11px";
    gelReset.style.padding = "4px 7px";
    gelReset.onclick = () => { obj.gel_color = "#ffffff"; gelIn.value = "#ffffff"; renderPlot(); };
    gelWrap.appendChild(gelIn);
    gelWrap.appendChild(gelReset);
    grid.appendChild(makeField("Gel / Tinte Físico", gelWrap));

    const diffSel = document.createElement("select");
    const opts = DIFFUSION_PRESETS.includes(obj.diffusion) ? DIFFUSION_PRESETS : [obj.diffusion, ...DIFFUSION_PRESETS].filter(Boolean);
    opts.forEach(p => {
      const opt = document.createElement("option");
      opt.value = p; opt.textContent = p;
      if (obj.diffusion === p) opt.selected = true;
      diffSel.appendChild(opt);
    });
    diffSel.onchange = () => { obj.diffusion = diffSel.value; };
    grid.appendChild(makeField("Difusión (LEE/Rosco)", diffSel, "span-2"));
  } else if (selectedRef.kind === "camera") {
    grid.appendChild(makeField("Focal (mm)", numInput(obj.focal_mm, 1, v => obj.focal_mm = Math.max(10, v))));
    const sqSel = document.createElement("select");
    [1.0, 1.33, 1.5, 1.8, 2.0].forEach(s => {
      const opt = document.createElement("option");
      opt.value = s; opt.textContent = s === 1 ? "1.0x (Esférica)" : `${s}x Anamórfica`;
      if (obj.anamorphic_squeeze === s) opt.selected = true;
      sqSel.appendChild(opt);
    });
    sqSel.onchange = () => { obj.anamorphic_squeeze = parseFloat(sqSel.value); renderPhysicsStats(); renderPlot(); updateSummary(); };
    grid.appendChild(makeField("Factor Anamórfico", sqSel, "span-2"));
    grid.appendChild(makeField("Sensor Width (mm)", numInput(obj.sensor_width_mm, 0.1, v => obj.sensor_width_mm = Math.max(10, v))));
    grid.appendChild(makeField("Apertura (T-Stop)", numInput(obj.t_stop, 0.1, v => obj.t_stop = Math.max(0.95, v))));
    grid.appendChild(makeField("White Balance (K)", numInput(obj.white_balance_k ?? 6500, 100, v => obj.white_balance_k = Math.max(2000, Math.min(12000, v)))));
    grid.appendChild(makeField("Exposición (EV)", numInput(obj.exposure_ev ?? 0.0, 0.1, v => obj.exposure_ev = v)));
  } else if (selectedRef.kind === "modifier") {
    grid.appendChild(makeField("Ancho Bandera (m)", numInput(obj.width, 0.1, v => obj.width = Math.max(0.3, v))));
    grid.appendChild(makeField("Alto Bandera (m)", numInput(obj.height, 0.1, v => obj.height = Math.max(0.3, v))));
  } else if (selectedRef.kind === "bg") {
    grid.appendChild(makeField("Ancho Fondo (m)", numInput(obj.width, 0.2, v => obj.width = Math.max(1, v))));
    grid.appendChild(makeField("Profundidad (m)", numInput(obj.depth, 0.05, v => obj.depth = Math.max(0.05, v))));
    grid.appendChild(makeField("Ángulo Pared (°)", numInput(obj.angle_deg || 0, 1, v => obj.angle_deg = v)));
  } else if (selectedRef.kind === "subject") {
    grid.appendChild(makeField("Orientación Yaw (°)", numInput(obj.yaw_deg || 0, 5, v => obj.yaw_deg = v)));
    grid.appendChild(makeField("Inclinación Pitch (°)", numInput(obj.pitch_deg || 0, 2, v => obj.pitch_deg = v)));
    grid.appendChild(makeField("Ladeo Roll (°)", numInput(obj.roll_deg || 0, 2, v => obj.roll_deg = v)));
  }
}

function bindSvgDrag() {
  const svg = document.getElementById("plot-svg");
  function svgCoords(evt) {
    const pt = svg.createSVGPoint();
    pt.x = evt.clientX; pt.y = evt.clientY;
    return pt.matrixTransform(svg.getScreenCTM().inverse());
  }

  // Wheel zoom around cursor
  svg.addEventListener("wheel", evt => {
    evt.preventDefault();
    const p = svgCoords(evt);
    const factor = evt.deltaY > 0 ? 1.12 : 0.89;
    const newW = Math.max(180, Math.min(2600, plotVB.w * factor));
    const newH = Math.max(120, Math.min(1800, plotVB.h * factor));
    const rx = (p.x - plotVB.x) / plotVB.w;
    const ry = (p.y - plotVB.y) / plotVB.h;
    plotVB.x = p.x - rx * newW;
    plotVB.y = p.y - ry * newH;
    plotVB.w = newW;
    plotVB.h = newH;
    renderPlot();
  }, { passive: false });

  svg.addEventListener("pointerdown", evt => {
    // Middle mouse button OR clicking empty grid -> Pan viewport
    const target = evt.target.closest(".draggable");
    if (evt.button === 1 || (!target && evt.button === 0)) {
      evt.preventDefault();
      panState = { startX: evt.clientX, startY: evt.clientY, origVB: { ...plotVB } };
      svg.style.cursor = "grabbing";
      svg.setPointerCapture(evt.pointerId);
      return;
    }
    if (!target || evt.button !== 0) return;
    pushUndo();
    selectedRef = { kind: target.dataset.kind, id: target.dataset.id };
    dragState = { kind: target.dataset.kind, id: target.dataset.id };
    svg.setPointerCapture(evt.pointerId);
    renderPills();
    renderInspector();
    renderPlot();
  });

  svg.addEventListener("pointermove", evt => {
    if (panState) {
      const rect = svg.getBoundingClientRect();
      const dx = (evt.clientX - panState.startX) * (panState.origVB.w / Math.max(1, rect.width));
      const dy = (evt.clientY - panState.startY) * (panState.origVB.h / Math.max(1, rect.height));
      plotVB.x = panState.origVB.x - dx;
      plotVB.y = panState.origVB.y - dy;
      renderPlot();
      return;
    }
    if (!dragState) return;
    const p = svgCoords(evt);
    const obj = getSelectedObj();
    if (!obj) return;
    obj.x = Math.max(-10, Math.min(10, sx2m(p.x)));
    obj.y = Math.max(-10, Math.min(10, sy2m(p.y)));
    renderPhysicsStats();
    renderPlot();
    renderElevation();
    renderInspector();
  });

  svg.addEventListener("pointerup", () => {
    if (panState) { panState = null; svg.style.cursor = ""; }
    if (dragState) { dragState = null; saveCurrentShotSilent(); }
  });
}

const FC_BANDS = [
  [5,   [75, 0, 130]],
  [12,  [24, 52, 168]],
  [25,  [30, 144, 215]],
  [40,  [88, 94, 102]],
  [48,  [46, 178, 76]],
  [53,  [132, 136, 142]],
  [60,  [235, 136, 172]],
  [75,  [186, 190, 196]],
  [85,  [245, 224, 48]],
  [95,  [245, 134, 24]],
  [101, [235, 28, 36]],
];

function renderFalseColorOverlay() {
  const tog = document.getElementById("tog-falsecolor");
  const canvas = document.getElementById("fc-canvas");
  const img = document.getElementById("ref-img");
  if (!tog || !canvas || !img) return;
  if (!tog.checked || !img.complete || !img.naturalWidth) {
    canvas.style.display = "none";
    return;
  }
  const w = Math.min(960, img.naturalWidth);
  const h = Math.max(1, Math.round(img.naturalHeight * (w / img.naturalWidth)));
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(img, 0, 0, w, h);
  const idata = ctx.getImageData(0, 0, w, h);
  const d = idata.data;
  for (let i = 0; i < d.length; i += 4) {
    const ire = (0.2126 * d[i] + 0.7152 * d[i + 1] + 0.0722 * d[i + 2]) / 2.55;
    let rgb = FC_BANDS[FC_BANDS.length - 1][1];
    for (let b = 0; b < FC_BANDS.length; b++) {
      if (ire <= FC_BANDS[b][0]) { rgb = FC_BANDS[b][1]; break; }
    }
    d[i] = rgb[0]; d[i + 1] = rgb[1]; d[i + 2] = rgb[2];
  }
  ctx.putImageData(idata, 0, 0);
  canvas.style.display = "block";
}

function bindToolbar() {
  ["tog-pins", "tog-beams", "tog-fov", "tog-dist"].forEach(id => {
    document.getElementById(id).onchange = () => renderAll();
  });
  const fcTog = document.getElementById("tog-falsecolor");
  if (fcTog) fcTog.onchange = () => renderFalseColorOverlay();
  const refImg = document.getElementById("ref-img");
  if (refImg) refImg.onload = () => renderFalseColorOverlay();

  // False Color 2x2 Match Modal (Original vs Blender Cycles)
  const fcModal = document.getElementById("fc-modal");
  const fcImg = document.getElementById("fc-img");
  const fcLoad = document.getElementById("fc-loading");
  const fcBadge = document.getElementById("fc-ire-badge");
  const fcDl = document.getElementById("btn-fc-download");
  const runFalseColorMatch = async () => {
    if (!currentShot) return;
    fcModal.style.display = "flex";
    fcImg.style.display = "none";
    fcLoad.style.display = "block";
    fcLoad.textContent = "⏳ Renderizando cámara actual en Blender (Cycles GPU) y generando False Color 2×2...";
    fcBadge.textContent = "Renderizando...";
    try {
      const res = await fetch("/api/blender/falsecolor", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: currentShot.id, render_in_blender: true, send_first: false })
      });
      const out = await res.json();
      if (!out.ok) {
        fcLoad.textContent = "❌ " + (out.message || "No se pudo renderizar en Blender.");
        fcBadge.textContent = "Error";
        return;
      }
      fcImg.src = out.falsecolor_url;
      fcImg.style.display = "block";
      fcLoad.style.display = "none";
      fcDl.href = out.falsecolor_url;
      fcDl.download = `falsecolor_${currentShot.id}.png`;
      const rp = out.ire?.ref_p10_p50_p90 || [];
      const bp = out.ire?.render_p10_p50_p90 || [];
      fcBadge.textContent = rp.length ? `Ref IRE: ${rp.join("/")} · Blender IRE: ${bp.join("/")}` : "Listo";
    } catch (e) {
      fcLoad.textContent = "❌ Error conectando con el servidor: " + e.message;
      fcBadge.textContent = "Error";
    }
  };
  const btnMatchFc = document.getElementById("btn-match-fc");
  if (btnMatchFc) btnMatchFc.onclick = runFalseColorMatch;
  const btnFcRef = document.getElementById("btn-fc-refresh");
  if (btnFcRef) btnFcRef.onclick = runFalseColorMatch;
  const btnFcClose = document.getElementById("btn-fc-close");
  if (btnFcClose) btnFcClose.onclick = () => { fcModal.style.display = "none"; };
  if (fcModal) fcModal.onclick = (e) => { if (e.target === fcModal) fcModal.style.display = "none"; };
  window.addEventListener("keydown", (e) => { if (e.key === "Escape" && fcModal && fcModal.style.display === "flex") fcModal.style.display = "none"; });

  document.getElementById("btn-fit-plot").onclick = () => { fitPlotToView(); renderPlot(); };
  const triggerStudy = async () => {
    if (!currentShot) return;
    const res = await fetch("/api/request_study", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: currentShot.id })
    });
    const d = await res.json();
    if (d.ok) {
      shots = d.shots || shots;
      currentShot = d.shot;
      try { await navigator.clipboard.writeText(d.prompt || "Analiza el estudio de luz pendiente"); } catch (_) {}
      updatePendingOverlay();
      renderAll();
      toast("Comando copiado: pega Ctrl+V en Antigravity. La web se actualizará sola al terminar.");
    }
  };
  document.getElementById("btn-run-study").onclick = triggerStudy;
  document.getElementById("btn-run-study-top").onclick = triggerStudy;
  document.getElementById("btn-undo").onclick = doUndo;
  document.getElementById("btn-redo").onclick = doRedo;
  document.getElementById("btn-reset").onclick = () => {
    if (!currentShot || !baselineShots[currentShot.id]) return;
    pushUndo();
    currentShot = JSON.parse(baselineShots[currentShot.id]);
    renderAll();
    saveCurrentShotSilent();
    toast("Estudio restablecido a los valores originales.");
  };

  window.addEventListener("keydown", evt => {
    const tag = (document.activeElement?.tagName || "").toLowerCase();
    if (tag === "input" || tag === "textarea" || tag === "select") return;
    if ((evt.ctrlKey || evt.metaKey) && evt.key.toLowerCase() === "z") {
      evt.preventDefault();
      if (evt.shiftKey) doRedo();
      else doUndo();
    } else if ((evt.ctrlKey || evt.metaKey) && evt.key.toLowerCase() === "y") {
      evt.preventDefault();
      doRedo();
    }
  });

  document.getElementById("btn-add-light").onclick = () => {
    pushUndo();
    const id = "light_" + Date.now().toString(36);
    currentShot.lights.push({
      id, role: "accent", name: "Nueva Luz", fixture: "LED Area / Fresnel",
      diffusion: DIFFUSION_PRESETS[4], x: 1.8, y: 1.2, z: 2.0,
      width: 0.8, height: 0.8, spread_deg: 55, kelvin: 5000, watts: 150, ev: -1.0, color: "#34d399", enabled: true
    });
    selectedRef = { kind: "light", id };
    renderAll();
    saveCurrentShotSilent();
  };

  document.getElementById("btn-add-neg").onclick = () => {
    pushUndo();
    const id = "neg_" + Date.now().toString(36);
    currentShot.modifiers.push({
      id, type: "negative_fill", name: "Neg. Fill (4×4')", x: 1.5, y: 0.2, z: 1.35, width: 1.2, height: 1.2, enabled: true
    });
    selectedRef = { kind: "modifier", id };
    renderAll();
    saveCurrentShotSilent();
  };

  document.getElementById("btn-toggle-item").onclick = () => {
    const obj = getSelectedObj();
    if (!obj) return;
    pushUndo();
    obj.enabled = obj.enabled === false ? true : false;
    renderAll();
    saveCurrentShotSilent();
    toast(obj.enabled ? `'${obj.name}' activado.` : `'${obj.name}' desactivado (no se enviará a Blender).`);
  };

  document.getElementById("btn-delete-item").onclick = () => {
    pushUndo();
    if (selectedRef.kind === "light") currentShot.lights = currentShot.lights.filter(l => l.id !== selectedRef.id);
    if (selectedRef.kind === "modifier") currentShot.modifiers = currentShot.modifiers.filter(m => m.id !== selectedRef.id);
    selectedRef = { kind: "camera", id: "camera" };
    renderAll();
    saveCurrentShotSilent();
    toast("Elemento eliminado (pulsa Ctrl+Z para deshacer).");
  };

  document.getElementById("btn-save").onclick = async () => {
    await saveCurrentShotSilent();
    renderHistory();
    toast(`Estudio '${currentShot.title}' guardado en el historial.`);
  };

  document.getElementById("btn-copy-py").onclick = async () => {
    const res = await fetch("/api/blender/generate_script", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(currentShot)
    });
    const d = await res.json();
    await navigator.clipboard.writeText(d.script);
    toast("Script Python de Blender copiado al portapapeles.");
  };

  document.getElementById("btn-dl-json").onclick = () => {
    const blob = new Blob([JSON.stringify(currentShot, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${currentShot.id || "shot"}_lighting.json`;
    a.click();
  };

  document.getElementById("btn-send-blender").onclick = async () => {
    const btn = document.getElementById("btn-send-blender");
    btn.disabled = true;
    try {
      const res = await fetch("/api/blender/send", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(currentShot)
      });
      const d = await res.json();
      if (d.shot) {
        currentShot = d.shot;
        shots = d.shots || shots;
      } else {
        currentShot.calibration_status = d.ok ? "calibrating" : "error";
        currentShot.calibration_message = d.message || "";
      }
      if (d.prompt) {
        try { await navigator.clipboard.writeText(d.prompt); } catch (_) {}
      }
      updateBlenderStatusBadge();
      toast(d.message, !d.ok);
    } finally {
      btn.disabled = false;
    }
  };

  const fileIn = document.getElementById("file-input");
  const wrap = document.getElementById("frame-wrap");
  document.getElementById("btn-upload").onclick = () => fileIn.click();
  fileIn.onchange = () => { if (fileIn.files[0]) handleImageFile(fileIn.files[0]); fileIn.value = ""; };

  wrap.ondragover = e => { e.preventDefault(); wrap.classList.add("dragover"); };
  wrap.ondragleave = () => wrap.classList.remove("dragover");
  wrap.ondrop = e => {
    e.preventDefault();
    wrap.classList.remove("dragover");
    if (e.dataTransfer.files[0]) handleImageFile(e.dataTransfer.files[0]);
  };
}

function handleImageFile(file) {
  const reader = new FileReader();
  reader.onload = async () => {
    // Save current edits first so nothing is ever lost
    await saveCurrentShotSilent();
    const res = await fetch("/api/upload", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ filename: file.name, data_url: reader.result })
    });
    const d = await res.json();
    if (d.ok) {
      shots = d.shots || shots;
      baselineShots[d.shot.id] = JSON.stringify(d.shot);
      loadShot(d.shot);
      toast(`Nuevo estudio '${d.shot.title}' añadido al historial.`);
    }
  };
  reader.readAsDataURL(file);
}

init();
