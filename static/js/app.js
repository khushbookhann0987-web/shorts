const $ = (id) => document.getElementById(id);
const KEYS = ["ollama_url","ollama_model","tts_engine","voice","caption_theme","font_family","font_size","text_color","box_color","box_opacity","border_color","border_width","corner_radius","animation","transition","transition_duration","yt_privacy","yt_schedule"];
const THEMES = {
  neon:   {text_color:"#FFFFFF", box_color:"#0B1226", box_opacity:80, border_color:"#35E0FF", border_width:4, corner_radius:28},
  clean:  {text_color:"#111111", box_color:"#FFFFFF", box_opacity:92, border_color:"#FFFFFF", border_width:0, corner_radius:18},
  sunset: {text_color:"#FFF4E0", box_color:"#B3261E", box_opacity:85, border_color:"#FFB84D", border_width:5, corner_radius:44},
};
let jobId = null, since = 0, timer = null, current = null;

function setState(s, label) {
  document.body.dataset.state = s;
  $("stateBadge").textContent = label || s[0].toUpperCase() + s.slice(1);
}
function log(level, msg, t) {
  const d = document.createElement("div");
  d.className = level;
  const ts = document.createElement("span");
  ts.className = "t";
  ts.textContent = (t || new Date().toTimeString().slice(0, 8)) + "  ";
  d.append(ts, document.createTextNode(msg));
  $("log").appendChild(d);
  $("log").scrollTop = $("log").scrollHeight;
}
const fmt = (b) => b > 1e9 ? (b/1e9).toFixed(2)+" GB" : b > 1e6 ? (b/1e6).toFixed(1)+" MB" : (b/1e3).toFixed(0)+" KB";
async function api(url, opts) {
  const r = await fetch(url, opts);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || `Request failed (${r.status})`);
  return data;
}
const post = (url, body) => api(url, {method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify(body || {})});

function readSettings() {
  const s = {};
  KEYS.forEach((k) => { const el = $("s_" + k); if (el) s[k] = el.value; });
  return s;
}
function writeSettings(s) {
  KEYS.forEach((k) => { const el = $("s_" + k); if (el && s[k] !== undefined) el.value = s[k]; });
  syncOutputs(); updatePreview();
}
function syncOutputs() {
  document.querySelectorAll("output").forEach((o) => { o.textContent = $(o.id.replace("o_", "s_")).value; });
}
function updatePreview() {
  const p = $("capPreview"), v = (k) => $("s_" + k).value;
  const hex = v("box_color"), a = Math.round(v("box_opacity") * 2.55).toString(16).padStart(2, "0");
  Object.assign(p.style, {
    fontFamily: v("font_family") + ", sans-serif", fontWeight: 700, fontSize: (v("font_size") * 0.4) + "px",
    color: v("text_color"), background: hex + a, border: `${v("border_width") * 0.4}px solid ${v("border_color")}`,
    borderRadius: (v("corner_radius") * 0.4) + "px",
  });
}
async function loadVoices(keep) {
  const sel = $("s_voice");
  const d = await api("/api/voices?engine=" + $("s_tts_engine").value);
  sel.innerHTML = "";
  d.voices.forEach((v) => sel.add(new Option(v.name, v.id)));
  if (!d.voices.length) sel.add(new Option("No voices found", ""));
  if (keep && [...sel.options].some((o) => o.value === keep)) sel.value = keep;
  if (d.error) log("warn", d.error);
}
async function saveSettings(quiet) {
  const s = readSettings();
  if (s.yt_schedule) s.yt_schedule = s.yt_schedule;
  await post("/api/settings", s);
  if (!quiet) { log("ok", "Settings saved."); recover(); }
}
function recover() { if (document.body.dataset.state === "error") setState("idle"); }

async function refreshStorage() {
  const d = await api("/api/storage");
  $("cacheSize").textContent = fmt(d.cache);
  $("shortsSize").textContent = fmt(d.shorts);
}
async function refreshLibrary() {
  const d = await api("/api/shorts");
  const lib = $("library");
  lib.innerHTML = "";
  d.shorts.forEach((s) => {
    const row = document.createElement("div");
    row.className = "item";
    const a = document.createElement("a");
    a.textContent = s.title;
    a.onclick = () => show(s.filename, s.meta);
    const sz = document.createElement("span");
    sz.className = "muted";
    sz.textContent = fmt(s.size);
    row.append(a, sz);
    lib.appendChild(row);
  });
}
function show(filename, meta) {
  current = filename;
  const v = $("player");
  v.src = "/media/output/" + filename + "?t=" + Date.now();
  v.hidden = false; $("idleMsg").hidden = true;
  $("download").href = "/media/output/" + filename + "?download=1";
  $("actions").hidden = false;
  const m = $("meta");
  m.hidden = !meta || !meta.title;
  m.replaceChildren();
  if (meta && meta.title) {
    const t = document.createElement("b"); t.textContent = meta.title;
    const p = document.createElement("p"); p.textContent = meta.description || "";
    const g = document.createElement("div"); g.className = "muted"; g.textContent = (meta.tags || []).map((x) => "#" + x).join(" ");
    m.append(t, p, g);
  }
}

async function generate() {
  const topic = $("topic").value.trim();
  if (topic.length < 3) { log("warn", "Enter a topic first."); return; }
  $("generate").disabled = true;
  $("log").innerHTML = "";
  try {
    await saveSettings(true);
    const d = await post("/api/generate", {topic});
    jobId = d.job_id; since = 0;
    setState("processing");
    poll();
  } catch (e) {
    log("error", e.message); setState("error"); $("generate").disabled = false;
  }
}
async function poll() {
  try {
    const j = await api(`/api/jobs/${jobId}?since=${since}`);
    j.logs.forEach((l) => log(l.level, l.msg, l.t));
    since = j.next;
    $("bar").style.width = j.progress + "%";
    $("stepLabel").textContent = j.step;
    if (j.status === "running") { timer = setTimeout(poll, 700); return; }
    $("generate").disabled = false;
    if (j.status === "done") {
      setState("success", "Done");
      show(j.result.filename, j.result);
      refreshLibrary(); refreshStorage();
    } else {
      setState("error");
      $("stepLabel").textContent = "Failed";
    }
  } catch (e) {
    log("error", e.message); setState("error"); $("generate").disabled = false;
  }
}

async function loadHealth() {
  const d = await api("/api/health");
  const h = $("health");
  h.replaceChildren();
  Object.entries(d.checks).forEach(([name, c]) => {
    const r = document.createElement("div");
    r.className = c.ok ? "good" : "bad";
    r.textContent = `${c.ok ? "ok " : "!! "} ${name}: ${c.detail}`;
    h.appendChild(r);
  });
}
async function ytStatus() {
  const d = await api("/api/youtube/status");
  $("ytStatus").textContent = d.authorized ? "Connected" : d.secrets_found ? "Not connected" : "client_secret.json missing";
}

document.addEventListener("DOMContentLoaded", async () => {
  $("generate").onclick = generate;
  $("saveSettings").onclick = () => saveSettings(false).catch((e) => log("error", e.message));
  $("clearLog").onclick = () => ($("log").innerHTML = "");
  document.querySelectorAll("[id^=s_]").forEach((el) => el.addEventListener("input", () => {
    if (THEMES[el.id === "s_caption_theme" ? el.value : null]) writeSettings({...readSettings(), ...THEMES[el.value]});
    else if (el.id !== "s_caption_theme" && /text_color|box_|border_|corner|font/.test(el.id)) $("s_caption_theme").value = "custom";
    syncOutputs(); updatePreview();
  }));
  $("s_tts_engine").onchange = () => loadVoices();
  $("clearCache").onclick = async () => { const d = await post("/api/clear-cache"); log("ok", `Cache cleared (${fmt(d.freed)} freed).`); recover(); refreshStorage(); };
  $("clearShorts").onclick = async () => {
    if (!confirm("Delete all finished Shorts?")) return;
    const d = await post("/api/clear-shorts"); log("ok", `Shorts cleared (${fmt(d.freed)} freed).`);
    recover(); refreshStorage(); refreshLibrary();
  };
  $("ytConnect").onclick = async () => {
    log("info", "Opening Google sign-in in a new browser tab...");
    try { await post("/api/youtube/auth"); log("ok", "YouTube connected."); recover(); }
    catch (e) { log("error", e.message); setState("error"); }
    ytStatus();
  };
  $("upload").onclick = async () => {
    if (!current) return;
    log("info", "Uploading to YouTube...");
    const sch = $("s_yt_schedule").value;
    try {
      const d = await post("/api/youtube/upload", {filename: current, privacy: $("s_yt_privacy").value, schedule: sch ? new Date(sch).toISOString() : null});
      log("ok", "Uploaded: " + d.url); recover();
    } catch (e) { log("error", e.message); setState("error"); }
  };
  try {
    const s = await api("/api/settings");
    writeSettings(s);
    await loadVoices(s.voice);
    await Promise.all([refreshStorage(), refreshLibrary(), loadHealth(), ytStatus()]);
  } catch (e) { log("error", e.message); }
  log("info", "Ready. Enter a topic and press Generate Short.");
});
