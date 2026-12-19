// Golf Watch web app: phone, PC and TV (add ?tv=1, or it switches on for a remote-only big screen).
const $ = (sel, el = document) => el.querySelector(sel);
const app = $("#app");
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const api = async (path, opts = {}) => {
  const r = await fetch("/api" + path, { headers: { "content-type": "application/json" }, ...opts });
  if (!r.ok) throw new Error(`${r.status} ${path}`);
  return r.json();
};
const hms = (s) => {
  if (!s) return "";
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = Math.floor(s % 60);
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(x).padStart(2, "0")}` : `${m}:${String(x).padStart(2, "0")}`;
};
const ago = (iso) => {
  if (!iso) return "";
  const d = (Date.now() - Date.parse(iso + "Z")) / 864e5;
  return d < 1 ? "today" : d < 2 ? "yesterday" : d < 30 ? `${Math.floor(d)}d ago` : d < 365 ? `${Math.floor(d / 30)}mo ago` : `${Math.floor(d / 365)}y ago`;
};
function toast(msg) {
  let t = $(".toast"); if (!t) { t = document.createElement("div"); t.className = "toast"; document.body.append(t); }
  t.textContent = msg; t.classList.add("show"); clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove("show"), 1800);
}

// ---------- TV mode and remote navigation ----------
const params = new URLSearchParams(location.search);
if (params.get("tv") === "1") localStorage.setItem("gw.tv", "1");
if (params.get("tv") === "0") localStorage.removeItem("gw.tv");
const TV = localStorage.getItem("gw.tv") === "1";
document.body.classList.toggle("tv", TV);

function focusables() {
  return [...document.querySelectorAll("[data-focus]")].filter((e) => e.offsetParent !== null);
}
function moveFocus(dir) {
  const cur = document.activeElement?.hasAttribute?.("data-focus") ? document.activeElement : null;
  const all = focusables();
  if (!cur) { all[0]?.focus(); return; }
  const a = cur.getBoundingClientRect(), ac = { x: a.left + a.width / 2, y: a.top + a.height / 2 };
  let best = null, bestScore = Infinity;
  for (const el of all) {
    if (el === cur) continue;
    const b = el.getBoundingClientRect(), bc = { x: b.left + b.width / 2, y: b.top + b.height / 2 };
    const dx = bc.x - ac.x, dy = bc.y - ac.y;
    const ok = { left: dx < -4, right: dx > 4, up: dy < -4, down: dy > 4 }[dir];
    if (!ok) continue;
    const main = dir === "left" || dir === "right" ? Math.abs(dx) : Math.abs(dy);
    const cross = dir === "left" || dir === "right" ? Math.abs(dy) : Math.abs(dx);
    const navJump = !!cur.closest("#nav") !== !!el.closest("#nav") && (dir === "up" || dir === "down") ? 5000 : 0;
    const score = main + cross * 2.5 + navJump;
    if (score < bestScore) { bestScore = score; best = el; }
  }
  if (best) { best.focus(); best.scrollIntoView({ block: "nearest", inline: "nearest", behavior: "smooth" }); }
}
document.addEventListener("keydown", (e) => {
  const dirs = { ArrowLeft: "left", ArrowRight: "right", ArrowUp: "up", ArrowDown: "down" };
  if (dirs[e.key] && (TV || document.activeElement?.hasAttribute?.("data-focus"))) { e.preventDefault(); moveFocus(dirs[e.key]); }
  if ((e.key === "Escape" || e.key === "Backspace" || e.key === "BrowserBack" || e.keyCode === 4) && location.hash.startsWith("#/watch")) {
    e.preventDefault(); history.back();
  }
});

// ---------- cards ----------
function card(v) {
  const part = v.group ? `<div class="tag">${esc(v.group.kind === "storyline" ? "Storyline" : "Part")} ${v.group.part} of ${v.group.of}</div>` : "";
  return `<a class="card" href="#/watch/${v.id}" data-focus>
    <div class="thumbwrap"><div class="thumb ${v.blur_thumb ? "blur" : ""}" style="background-image:url('${v.thumb}')"></div>
      ${v.duration_s ? `<span class="dur">${hms(v.duration_s)}</span>` : ""}</div>
    ${v.progress ? `<div class="bar"><i style="width:${Math.min(100, v.progress * 100).toFixed(0)}%"></i></div>` : ""}
    <div class="meta">${part}<div class="t ${v.masked ? "masked" : ""}">${esc(v.title)}</div>
      <div class="c">${esc(v.channel)} · ${esc(v.kind_label)} · ${ago(v.published)}</div></div></a>`;
}

// ---------- pages ----------
const FILTERS = [["", "All"], ["match,multipart", "Matches"], ["event_episode", "Events"], ["break_x", "Break-X"],
  ["course_vlog", "Courses"], ["tour", "Tour"], ["lesson", "Lessons"], ["gear", "Gear"]];

async function home() {
  const kind = params.get("kind") || sessionStorage.getItem("gw.kind") || "";
  const [s, f] = await Promise.all([api("/settings"), api("/feed" + (kind ? `?kind=${kind}` : ""))]);
  app.innerHTML = `
    <div class="header"><h1>Golf Watch</h1>${s.spoiler_free ? `<span class="pill">Spoiler-free on</span>` : ""}</div>
    <div class="chips">${FILTERS.map(([k, l]) => `<button class="chip ${k === kind ? "on" : ""}" data-kind="${k}" data-focus>${l}</button>`).join("")}</div>
    ${f.continue.length ? `<h2>Continue</h2><div class="row">${f.continue.map(card).join("")}</div>` : ""}
    <h2>New from your golfers</h2>
    <div class="list">${f.items.map(card).join("") || `<p class="muted">Nothing new. Run <code>python -m gw fetch</code>.</p>`}</div>
    ${f.items.length ? `<p class="muted small">${f.items.length} unwatched, then you're caught up.</p>` : ""}`;
  app.querySelectorAll("[data-kind]").forEach((b) => b.onclick = () => { sessionStorage.setItem("gw.kind", b.dataset.kind); home(); });
  if (TV) (app.querySelector(".card[data-focus]") || focusables()[0])?.focus();
}

let ytReady = null;
function loadYT() {
  if (ytReady) return ytReady;
  ytReady = new Promise((res) => {
    window.onYouTubeIframeAPIReady = res;
    const s = document.createElement("script"); s.src = "https://www.youtube.com/iframe_api"; document.head.append(s);
  });
  return ytReady;
}

async function watch(id) {
  const v = await api(`/video/${id}`);
  let justGolf = localStorage.getItem("gw.justGolf") === "1";
  const parts = v.group?.items?.length > 1
    ? `<h2>${esc(v.group.kind === "storyline" ? "Storyline" : "All parts")}</h2><div class="parts">${v.group.items.map((p, i) =>
      `<a href="#/watch/${p.id}" data-focus class="${p.id === v.id ? "here" : ""}">${esc(p.label || `Part ${i + 1}`)}</a>`).join("")}</div>` : "";
  app.innerHTML = `
    <div class="player"><div id="yt"></div></div>
    <h1 style="margin-top:12px" class="${v.masked ? "masked" : ""}">${esc(v.title)}</h1>
    <p class="muted">${esc(v.channel)} · ${esc(v.kind_label)} · ${hms(v.duration_s)}
      ${v.people.length ? " · " + v.people.map((p) => `<a href="#/person/${p.id}">${esc(p.name)}</a>`).join(", ") : ""}</p>
    <div class="controls">
      ${v.resume_s > 30 ? `<button data-focus id="resume" class="primary">Resume at ${hms(v.resume_s)}</button>` : ""}
      <button data-focus id="justgolf" class="chip ${justGolf ? "on" : ""}">Just the golf</button>
      <button data-focus id="back30">−30s</button><button data-focus id="fwd30">+30s</button>
      <button data-focus id="done">Mark watched</button>
      <button data-focus id="hide">Not interested</button>
    </div>
    <p class="muted small">${v.segments.length ? `${v.segments.length} sponsor/intro segments from SponsorBlock will be skipped.` : "No SponsorBlock segments yet for this video."}</p>
    ${parts}`;
  await loadYT();
  let lastSave = 0, finishedSent = false;
  const skipSet = () => new Set(justGolf ? v.just_golf_categories : v.skip_categories);
  const player = new YT.Player("yt", {
    videoId: v.id,
    playerVars: { rel: 0, modestbranding: 1, playsinline: 1, start: Math.floor(v.resume_s || 0) },
    events: {
      onReady: (e) => { if (TV) e.target.playVideo(); },
      onStateChange: (e) => { if (e.data === YT.PlayerState.ENDED) save(true); },
    },
  });
  async function save(finished = false) {
    const t = player.getCurrentTime?.() || 0, d = player.getDuration?.() || v.duration_s || 0;
    finished = finished || (d && t / d > 0.95);
    if (finished && finishedSent) return;
    finishedSent = finishedSent || finished;
    await api(`/video/${v.id}/progress`, { method: "POST", body: JSON.stringify({ position_s: t, finished }) });
  }
  const tick = setInterval(() => {
    if (!player.getCurrentTime) return;
    const t = player.getCurrentTime(), skip = skipSet();
    for (const s of v.segments) {
      if (skip.has(s.category) && t >= s.start && t < s.end - 0.5) { player.seekTo(s.end, true); toast(`Skipped ${s.category}`); break; }
    }
    if (Date.now() - lastSave > 10000) { lastSave = Date.now(); save(); }
  }, 700);
  window.addEventListener("hashchange", () => { clearInterval(tick); save(); }, { once: true });
  $("#resume")?.addEventListener("click", () => player.seekTo(v.resume_s, true));
  $("#justgolf").onclick = (e) => { justGolf = !justGolf; localStorage.setItem("gw.justGolf", justGolf ? "1" : "0"); e.target.classList.toggle("on", justGolf); toast(justGolf ? "Skipping intros, outros and ads reads" : "Skipping ad reads only"); };
  $("#back30").onclick = () => player.seekTo(Math.max(0, player.getCurrentTime() - 30), true);
  $("#fwd30").onclick = () => player.seekTo(player.getCurrentTime() + 30, true);
  $("#done").onclick = async () => { await save(true); toast("Marked watched"); };
  $("#hide").onclick = async () => { await api(`/video/${v.id}/hide`, { method: "POST" }); history.back(); };
  if (TV) $("#resume, #justgolf")?.focus();
}

async function storylines() {
  const [sl, mp] = await Promise.all([api("/groupings?kind=storyline"), api("/groupings?kind=multipart")]);
  const li = (g) => `<a class="panel" style="display:block" href="#/group/${g.id}" data-focus><b>${esc(g.name)}</b><div class="muted small">${g.videos} videos${g.confirmed ? "" : " · unconfirmed"}</div></a>`;
  app.innerHTML = `<h1>Storylines</h1><p class="muted">Unofficial: the same players meeting across videos and channels.</p>
    ${sl.map(li).join("") || `<p class="muted">None confirmed yet. Check Review.</p>`}
    <h2>Multi-part matches</h2>${mp.map(li).join("") || `<p class="muted">None yet.</p>`}`;
}

async function people() {
  const list = await api("/people");
  app.innerHTML = `<h1>Players</h1><div class="list">${list.map((p) =>
    `<a class="panel" href="#/person/${p.id}" data-focus><b>${esc(p.name)}</b><div class="muted small">${p.videos} videos</div></a>`).join("")}</div>`;
}

async function person(id) {
  const p = await api(`/people/${id}`);
  const hc = p.handicap.index != null ? `<b style="font-size:28px">${p.handicap.index.toFixed(1)}</b> <span class="muted">from ${p.handicap.rounds_counted} on-camera rounds</span>`
    : `<span class="muted">Needs ${p.handicap.needed} more confirmed stroke-play rounds</span>`;
  app.innerHTML = `<h1>${esc(p.name)}</h1>
    <div class="panel"><div class="muted small">On-camera handicap (WHS method)</div>${hc}</div>
    <h2>Appears on</h2><div class="panel"><table>${p.appearances.map((a) => `<tr><td>${esc(a.channel)}</td><td class="muted">${a.videos}</td></tr>`).join("") || "<tr><td class='muted'>No videos linked yet</td></tr>"}</table></div>
    <h2>Rivalries</h2><div class="panel"><table>${p.rivalries.map((r) => `<tr><td>${esc(r.opponent)}</td><td class="muted">${r.meetings} meetings</td><td>${r.record ?? "<span class='pill'>Record hidden</span>"}</td></tr>`).join("") || "<tr><td class='muted'>Records appear once results are confirmed</td></tr>"}</table></div>`;
}

function describe(r) {
  const p = r.proposal || {};
  const vids = (r.videos || []).map((v) => `<li><a href="#/watch/${v.id}">${esc(v.title)}</a> <span class="muted small">${esc(v.channel)}</span></li>`).join("");
  if (r.kind === "grouping") return `<p>${p.type === "storyline" ? `Treat these as one storyline: <b>${esc(p.name || "")}</b>` : `These look like parts of one match${p.hint ? ` (“${esc(p.hint)}”)` : ""}${p.why ? `: ${esc(p.why)}` : ""}`}</p><ol>${vids}</ol>`;
  if (r.kind === "players") return `<p>New players named: <b>${esc((p.new_people || []).join(", "))}</b>. Add them?</p>`;
  if (r.kind === "course") return `<p>Played at <b>${esc(p.course)}</b>? Add this course?</p>`;
  if (r.kind === "result") return `<p>Result: <b>${esc(p.summary || p.winner_side || "")}</b> <span class="muted small">(only shown here; hidden elsewhere until watched)</span></p>`;
  return `<pre class="small muted" style="white-space:pre-wrap">${esc(JSON.stringify(p, null, 1))}</pre>`;
}

async function review() {
  const items = await api("/review");
  app.innerHTML = `<h1>Review</h1><p class="muted">Things the app wasn't sure of. Confirming them builds storylines, results and records.</p>
    ${items.map((r) => `<div class="panel" data-id="${r.id}">
      <div class="tag">${esc(r.kind)} · ${(r.confidence * 100).toFixed(0)}% sure</div>
      ${r.video ? `<div><a href="#/watch/${r.video.id}">${esc(r.video.title)}</a> <span class="muted small">${esc(r.video.channel)}</span></div>` : ""}
      ${describe(r)}
      ${r.kind === "grouping" ? `<input placeholder="Name (optional)" style="width:100%;margin-bottom:8px;padding:8px;background:var(--bg);color:var(--text);border:1px solid var(--line);border-radius:8px">` : ""}
      <button class="primary" data-act="accept" data-focus>Confirm</button> <button data-act="reject" data-focus>Reject</button></div>`).join("") || `<p class="muted">All clear.</p>`}`;
  app.querySelectorAll("[data-act]").forEach((b) => b.onclick = async () => {
    const box = b.closest("[data-id]");
    await api(`/review/${box.dataset.id}`, { method: "POST", body: JSON.stringify({ action: b.dataset.act, name: $("input", box)?.value || null }) });
    box.remove(); updateReviewCount();
  });
}

async function settings() {
  const [s, us] = await Promise.all([api("/settings"), api("/universes")]);
  const row = (label, key, on) => `<div class="toggle"><span>${label}</span><button class="chip ${on ? "on" : ""}" data-key="${key}" data-focus>${on ? "On" : "Off"}</button></div>`;
  app.innerHTML = `<h1>Settings</h1><div class="panel">
    ${row("Spoiler-free (hide results, scores and telling thumbnails until watched)", "spoiler_free", s.spoiler_free)}
    ${row("Hide Shorts", "hide_shorts", s.hide_shorts)}
    <div class="toggle"><span>TV layout on this device</span><button class="chip ${TV ? "on" : ""}" id="tv" data-focus>${TV ? "On" : "Off"}</button></div></div>
    <h2>Universes</h2><div class="panel">${us.map((u) => `<div class="toggle"><span>${esc(u.name)}</span><button class="chip ${u.enabled ? "on" : ""}" data-u="${u.id}" data-focus>${u.enabled ? "Shown" : "Hidden"}</button></div>`).join("") || "<span class='muted'>Run python -m gw seed</span>"}</div>
    <p class="muted small">Video plays in YouTube's own player. YouTube's own ads only go away with YouTube Premium; sponsor reads are skipped using SponsorBlock.</p>`;
  app.querySelectorAll("[data-key]").forEach((b) => b.onclick = async () => { await api("/settings", { method: "PUT", body: JSON.stringify({ [b.dataset.key]: !b.classList.contains("on") }) }); settings(); });
  app.querySelectorAll("[data-u]").forEach((b) => b.onclick = async () => { await api(`/universes/${b.dataset.u}?enabled=${!b.classList.contains("on")}`, { method: "PUT" }); settings(); });
  $("#tv").onclick = () => { location.href = "/?tv=" + (TV ? "0" : "1"); };
}

async function updateReviewCount() {
  try { const n = (await api("/review")).length; $("#review-count").textContent = n ? n : ""; } catch { /* offline */ }
}

async function route() {
  const [, page, arg] = location.hash.split("/");
  document.querySelectorAll("#nav a").forEach((a) => a.classList.toggle("active", a.dataset.tab === (page || "home")));
  try {
    if (page === "watch") await watch(arg);
    else if (page === "storylines" || page === "group") await storylines();
    else if (page === "people") await people();
    else if (page === "person") await person(arg);
    else if (page === "review") await review();
    else if (page === "settings") await settings();
    else await home();
  } catch (e) { app.innerHTML = `<p class="muted">Couldn't load: ${esc(e.message)}. Is the server running?</p>`; }
  window.scrollTo(0, 0);
}
window.addEventListener("hashchange", route);
route(); updateReviewCount();
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
