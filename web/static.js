// Golf Watch without a server: library pages come from data/*.json (rebuilt hourly by GitHub), and everything
// personal (watched, resume points, settings, playlists, hidden videos, channel and universe choices) lives on
// this device. app.js calls window.GW_STATIC_API instead of the server when window.GW_STATIC is set.
(() => {
  const LS = (k, d) => { try { return JSON.parse(localStorage.getItem("gw." + k)) ?? d; } catch { return d; } };
  const SAVE = (k, v) => { try { localStorage.setItem("gw." + k, JSON.stringify(v)); } catch { /* full or blocked */ } };
  const state = { watch: LS("watch", {}), settings: LS("settings", {}), lists: LS("lists", []), offUni: LS("offUni", []),
    offCh: LS("offCh", []), ukCh: LS("ukCh", null), follow: LS("follow", {}), cards: LS("cards", {}) };
  const persist = (k) => SAVE(k, state[k]);
  const staticKey = (p) => p.replace(/^\//, "").replace("?", "__").replace(/&/g, "_").replace(/=/g, "-").replace(/[^A-Za-z0-9_./-]/g, "_") + ".json";
  const cache = new Map();
  async function load(path) {
    const k = staticKey(path);
    if (cache.has(k)) return structuredClone(cache.get(k));
    let j = null;
    if (window.GW_REMOTE) { // the newest library from GitHub; the copy inside the app when offline or not built yet
      try {
        const ctl = new AbortController(); const tm = setTimeout(() => ctl.abort(), 5000);
        const r = await fetch(window.GW_REMOTE + "data/" + k, { signal: ctl.signal, cache: "no-cache" }); clearTimeout(tm);
        if (r.ok) j = await r.json();
      } catch { /* offline or not published yet */ }
    }
    if (!j) {
      const r = await fetch("data/" + k);
      if (!r.ok) throw new Error(r.status === 404 ? "Not in the library yet" : `Couldn't load (${r.status})`);
      j = await r.json();
    }
    cache.set(k, j); return structuredClone(j);
  }
  let defaults = null;
  async function settings() {
    defaults ??= await load("/settings").catch(() => ({ spoiler_free: true, hide_shorts: true, skip_categories: ["sponsor", "selfpromo", "interaction"], just_golf_categories: ["sponsor", "selfpromo", "interaction", "intro", "outro"] }));
    return { ...defaults, spoiler_free: true, ...state.settings };
  }

  // Personalise every video card in a response: watched, progress, spoilers, hidden.
  function personalise(x, s) {
    if (Array.isArray(x)) return x.map((y) => personalise(y, s)).filter((y) => !(y && y.thumb && (state.watch[y.id]?.hidden || state.offUni.includes(y.uni) || state.offCh.includes(y.channel))));
    if (!x || typeof x !== "object") return x;
    for (const k of Object.keys(x)) if (x[k] && typeof x[k] === "object") x[k] = personalise(x[k], s);
    if (x.thumb && x.title_raw) {
      const w = state.watch[x.id] || {};
      x.finished = !!w.finished;
      x.progress = w.pos && x.duration_s ? w.pos / x.duration_s : 0;
      const hide = s.spoiler_free && !x.finished;
      x.title = hide ? x.title_masked : x.title_raw;
      x.masked = hide && x.title_masked !== x.title_raw;
      x.blur_thumb = hide;
    }
    return x;
  }
  const remember = (v) => { if (v?.id && v.thumb) { state.cards[v.id] = { id: v.id, title_raw: v.title_raw, title_masked: v.title_masked, channel: v.channel, thumb: v.thumb, duration_s: v.duration_s, kind: v.kind, kind_label: v.kind_label, published: v.published, skin: v.skin, tag: v.tag, uni: v.uni }; persist("cards"); } };

  const routes = [
    [/^\/settings$/, async (m, o) => {
      if (o.method === "PUT") { Object.assign(state.settings, JSON.parse(o.body)); persist("settings"); }
      return settings();
    }],
    [/^\/competitions$/, async () => {
      const cs = await load("/competitions");
      for (const c of cs) c.new = (c.episode_ids || []).filter((id) => !state.watch[id]?.finished).length;
      return cs;
    }],
    [/^\/home$/, async () => {
      const h = await load("/home");
      const done = (id) => state.watch[id]?.finished;
      h.items = h.items.filter((v) => !done(v.id));
      h.hero = h.hero.filter((v) => !done(v.id));
      for (const st of h.storylines) st.new = (st.video_ids || []).filter((id) => !done(id)).length;
      h.storylines.sort((a, b) => (b.new > 0) - (a.new > 0));
      h.continue = Object.entries(state.watch).filter(([id, w]) => !w.finished && !w.hidden && w.pos > 30 && state.cards[id])
        .sort((a, b) => b[1].t - a[1].t).slice(0, 10).map(([id]) => ({ ...state.cards[id] }));
      return h;
    }],
    [/^\/video\/([^/]+)\/progress$/, async (m, o) => {
      const b = JSON.parse(o.body); const w = state.watch[m[1]] || {};
      state.watch[m[1]] = { ...w, pos: b.position_s, finished: w.finished || b.finished, t: Date.now() }; persist("watch"); return { ok: true };
    }],
    [/^\/video\/([^/]+)\/hide$/, async (m) => { state.watch[m[1]] = { ...(state.watch[m[1]] || {}), hidden: true, t: Date.now() }; persist("watch"); return { ok: true }; }],
    [/^\/video\/([^/]+)$/, async (m) => {
      const v = await load(`/video/${m[1]}`); remember(v);
      const w = state.watch[m[1]]; v.resume_s = w && !w.finished ? w.pos || 0 : 0; v.offline = false;
      const s = await settings(); v.skip_categories = s.skip_categories; v.just_golf_categories = s.just_golf_categories;
      return v;
    }],
    [/^\/offline/, async () => ({ enabled: false, items: [] })],
    [/^\/review/, async () => []],
    [/^\/auth\/status$/, async () => ({ required: false, signed_in: true, static: true })],
    [/^\/admin\/youtube-key$/, async () => ({ set: true, static: true })],
    [/^\/lessons\?text=/, async () => ({ tags: [], videos: [] })],
    [/^\/universes\/(\d+)\?enabled=(true|false)$/, async (m) => {
      const id = Number(m[1]); state.offUni = state.offUni.filter((x) => x !== id); if (m[2] === "false") state.offUni.push(id); persist("offUni"); return { ok: true };
    }],
    [/^\/universes$/, async () => (await load("/universes")).map((u) => ({ ...u, enabled: !state.offUni.includes(u.id) }))],
    [/^\/channels\/(.+)$/, async (m, o) => {
      const id = decodeURIComponent(m[1]); const b = JSON.parse(o.body || "{}"); const chans = await load("/channels"); const ch = chans.find((c) => c.id === id);
      if (ch && "enabled" in b) { state.offCh = state.offCh.filter((n) => n !== ch.name); if (!b.enabled) state.offCh.push(ch.name); persist("offCh"); }
      return { ok: true };
    }],
    [/^\/channels$/, async () => (await load("/channels")).map((c) => ({ ...c, enabled: !state.offCh.includes(c.name) }))],
    [/^\/products\/(\d+)\?followed=(true|false)$/, async (m) => { state.follow[m[1]] = m[2] === "true"; persist("follow"); return { ok: true }; }],
    [/^\/products\/(\d+)\?include_sponsored=(true|false)$/, async (m) => {
      const p = await load(`/products/${m[1]}?include_sponsored=true`);
      if (m[2] === "false") p.videos = p.videos.filter((v) => !v.sponsored);
      if (m[1] in state.follow) p.followed = state.follow[m[1]]; return p;
    }],
    [/^\/products$/, async () => (await load("/products")).map((p) => (p.id in state.follow ? { ...p, followed: state.follow[p.id] } : p))],
    // range playlists, kept on this device
    [/^\/playlists\?name=(.+)$/, async (m) => { const id = Date.now(); state.lists.push({ id, name: decodeURIComponent(m[1]), items: [] }); persist("lists"); return { id }; }],
    [/^\/playlists\/(\d+)\/items\/(\d+)$/, async (m) => { const l = state.lists.find((x) => x.id == m[1]); if (l) l.items = l.items.filter((i) => i.id != m[2]); persist("lists"); return { ok: true }; }],
    [/^\/playlists\/(\d+)\/items$/, async (m, o) => {
      const l = state.lists.find((x) => x.id == m[1]); const b = JSON.parse(o.body); const c = state.cards[b.video_id] || {};
      l.items.push({ id: Date.now(), video_id: b.video_id, start: b.start ?? null, end: b.end ?? null, note: b.note ?? null, title: c.title_raw || b.video_id, channel: c.channel || "" });
      persist("lists"); return { ok: true };
    }],
    [/^\/playlists\/(\d+)$/, async (m) => structuredClone(state.lists.find((x) => x.id == m[1]) || { id: m[1], name: "Playlist", items: [] })],
    [/^\/playlists$/, async () => state.lists.map((l) => ({ id: l.id, name: l.name, items: l.items.length }))],
  ];

  window.GW_STATIC_API = async (path, opts = {}) => {
    for (const [re, fn] of routes) { const m = path.match(re); if (m) return fn(m, opts); }
    if (opts.method && opts.method !== "GET") return { ok: true };
    return personalise(await load(path), await settings());
  };
  window.GW_LIBRARY_BUILT = () => load("/built").then((b) => b.built).catch(() => null);
})();
