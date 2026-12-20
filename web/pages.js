// The redesigned pages. Uses helpers from app.js: $, app, esc, api, hms, ago, card, grid, paint, vars, av, texClass, BRAND, TV, toast.
const SF = () => !$("#spoiler").hidden;
const back = `<a class="iconbtn" href="javascript:history.back()" data-focus aria-label="Back" style="position:absolute;left:14px;top:72px;z-index:3"><svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 6l-6 6 6 6"/></svg></a>`;
const sec = (title, sub, body, right = "") => `<section class="sec"><div class="sechead"><h2>${title}</h2>${right || (sub ? `<span class="sub">${sub}</span>` : "")}</div>${body}</section>`;
const heroBox = (k, mark, inner, { tex, split, h, art: a } = {}) => `<div class="hero" style="${vars(k)}${split ? `--t1:${split.s1};--t2:${split.s2};` : ""}${h ? `min-height:${h}px` : ""}">
  ${a ? a : `<div class="tex drift ${split ? "split" : tex ?? texClass(k)}"></div>${mark ? `<div class="mark" aria-hidden="true">${esc(mark)}</div>` : ""}`}<div class="scrim"></div>
  ${back}<div class="body">${inner}</div></div>`;
const ftile = (href, k, lab, sub) => `<a class="ft" href="${href}" data-focus style="${vars(k)}"><div class="tex ${texClass(k)}"></div><div class="lab">${esc(lab)}</div><div class="sub">${sub}</div></a>`;
const compLi = (x) => `<a class="li" href="#/competition/${x.id}" data-focus style="${vars(x.skin)}"><span class="av" style="--pc:${x.skin.ac};--s:44px;border-radius:12px;font-size:13px">${esc(x.ab)}</span>
  <span class="grow"><b>${esc(x.name)}</b><span class="muted small">${x.seasons} season${x.seasons === 1 ? "" : "s"} · ${x.episodes} episodes · ${x.channels.length} channels · ${x.extras} around it</span></span></a>`;
const HOME_FILTERS = [["", "Everything"], ["match,multipart", "Matches"], ["event_episode", "Events"], ["break_x", "Break-X"], ["course_vlog", "Course vlogs"], ["uk", "UK creators"]];

Object.assign(window.GW_ROUTES, {
  async library() {
    const [rev, e] = await Promise.all([api("/review"), api("/explore")]);
    const sk = Object.fromEntries(e.beyond.map((b) => [b.key, b.skin]));
    app.innerHTML = `<div class="wrap page"><h1>Library</h1><div class="tiles">
      ${ftile("#/tour", sk.tour, "Tour this week", "Highlights, full rounds, interviews")}
      ${ftile("#/lessons", sk.lesson, "Lessons", "By fault or skill, shared with Flagline")}
      ${ftile("#/gear", sk.gear, "Gear and my bag", "Videos on the clubs you use or follow")}
      ${ftile("#/courses", { ac: "#8CCFE0", hi: "#C4EAF3", rgb: "140,207,224", s1: "#3B3A24", s2: "#45432A", tex: "links" }, "Courses", "Every video at a course, hole by hole")}
      ${ftile("#/playlists", BRAND, "Range playlists", "Clips to take to the range")}
      ${ftile("#/feed/podcast", sk.podcast, "Podcasts", "Rough Cut, Talk Birdie To Me…")}
      ${ftile("#/review", { ac: "#FFB38A", hi: "#FFD6BF", rgb: "255,179,138", s1: "#4A2A1E", s2: "#553024" }, "Review", `${rev.length} waiting`)}
      ${ftile("#/channels", BRAND, "Channels", "UK creators, universes, on or off")}</div></div>`;
  },
  async courses() {
    const [e, sg] = await Promise.all([api("/explore"), api("/suggested").catch(() => ({ channels: [], watching: [] }))]);
    const hiddenSg = JSON.parse(localStorage.getItem("gw.hiddenSuggest") || "[]");
    app.innerHTML = `<div class="wrap page"><h1>Courses</h1><div class="tiles">${e.courses.map((c) => ftile(`#/course/${c.id}`, c.skin, c.name.replace(/\s*\(.*\)/, ""), `${c.videos} videos · ${c.channels} channels · ${c.type}`)).join("")}</div></div>`;
  },
  // ---------- home: the hero carries the skin of whatever it shows ----------
  async home() {
    const kind = sessionStorage.getItem("gw.kind") || "";
    const [h, comps, cols] = await Promise.all([api("/home"), api("/competitions").catch(() => []), api("/collections").catch(() => [])]);
    const OTHER = ["tour", "lesson", "gear", "podcast", "other"];
    let items = h.items.filter((v) => !OTHER.includes(v.kind) && (!v.ch_group || v.ch_group === "creator"));
    if (kind) items = (await api(`/feed2?${kind === "uk" ? "region=UK" : `kind=${kind}`}`)).items.filter((v) => !v.finished);
    let i = 0;
    const slide = (n) => {
      const s = h.hero[n]; if (!s) return "";
      paint(s.skin);
      return heroBox(s.skin, s.mark, `<div class="badges"><span class="badge pulse">${esc(s.badge)}</span><span class="badge glass">${esc(s.kind_line)}</span></div>
        <div class="big ${s.masked ? "masked" : ""}">${esc(s.big || s.title)}</div>
        ${s.big ? `<div class="meta ${s.masked ? "masked" : ""}" style="font-weight:600;color:var(--text)">${esc(s.title)}</div>` : ""}
        <div class="meta">${esc(s.channel)} · ${hms(s.duration_s)} · ${ago(s.published)}</div>
        <div class="actions"><a class="btn primary" href="#/watch/${s.id}" data-focus>▶ Watch</a>
          <a class="btn" href="#/watch/${s.id}?golf=1" data-focus>Just the golf</a></div>
        <div class="dots">${h.hero.map((_, m) => `<button aria-label="Show ${m + 1}" data-dot="${m}" class="${m === n ? "on" : ""}"></button>`).join("")}</div>`,
        { art: art({ seed: s.id, skin: s.skin, ids: [s.id], faces: (s.faces || []).length >= 2 ? s.faces : [], kind: "hero", label: (s.mark || "").replace(/\n/g, " ") }) }).replace(back, "");
    };
    const faves = h.faves.map((p) => `<a class="fave" href="#/person/${p.id}" data-focus style="--ring:${p.new ? p.skin.ac : "var(--line)"}">${av(p, 56)}${p.new ? `<span class="n">${p.new}</span>` : ""}<span>${esc(p.name)}</span></a>`).join("");
    const stories = h.storylines.map((st) => {
      const [a, b] = st.people;
      return `<a class="ft" href="#/group/${st.id}" data-focus style="${vars(st.skin)}${b ? `--t1:${b.skin.s1};--t2:${b.skin.s2};` : ""}flex:0 0 260px;min-height:150px">
        ${art({ seed: "st" + st.id, skin: st.skin, faces: st.people, ids: (st.video_ids || []).slice(-4).reverse(), kind: "story" })}<div style="display:flex;justify-content:space-between;align-items:flex-start">
        <span style="display:flex">${st.people.map((p, n) => `<span style="margin-left:${n ? -10 : 0}px">${av(p, 40)}</span>`).join("")}</span>
        ${st.new ? `<span class="badge">${st.new} UNWATCHED</span>` : ""}</div>
        <div class="lab" style="margin-top:34px">${esc(st.people.map((p) => p.name.split(" ").pop()).join(" vs "))}</div>
        <div class="sub">${st.meetings} meetings · ${st.channels} channel${st.channels > 1 ? "s" : ""}</div></a>`;
    }).join("");
    app.innerHTML = `<div id="herobox">${slide(0)}</div>
      <div class="wrap">
        <div class="row faves" aria-label="Favourites">${faves}</div>
        ${h.continue.length ? sec("Continue", "", `<div class="row">${h.continue.map((v) => card(v)).join("")}</div>`) : ""}
        ${comps.length ? sec("Competitions", "every episode, from every channel, in order", `<div class="row">${comps.map((c) => `<a class="ft" href="#/competition/${c.id}" data-focus style="${vars(c.skin)}flex:0 0 260px;min-height:150px">
          ${art({ seed: "c" + c.id, skin: c.skin, ids: [...(c.episode_ids || [])].reverse().slice(0, 5), kind: "comp", label: c.ab })}<div style="display:flex;justify-content:space-between;align-items:flex-start"><span class="av" style="--pc:${c.skin.ac};--s:40px;border-radius:10px;font-size:13px">${esc(c.ab)}</span>
          ${c.new ? `<span class="badge">${c.new} UNWATCHED</span>` : `<span class="badge glass">ALL WATCHED</span>`}</div>
          <div class="lab" style="margin-top:30px">${esc(c.name.replace(/\s*\(.*\)/, ""))}</div>
          <div class="sub">${esc(c.last_season)} · ${c.episodes} episodes · ${c.channels.length} channels</div></a>`).join("")}</div>`, `<a href="#/explore" class="small">All</a>`) : ""}
        ${cols.length ? sec("Collections", "the same challenge, across every channel", `<div class="row">${cols.map((c) => `<a class="ft" href="${c.href}" data-focus style="${vars(c.skin)}flex:0 0 220px;min-height:130px">${art({ seed: c.key, skin: c.skin, ids: c.ids || [], kind: "collection", label: c.label })}
          <div class="lab" style="margin-top:44px">${esc(c.label)}</div><div class="sub">${c.videos} videos · ${c.channels} channels</div></a>`).join("")}</div>`) : ""}
        ${sec("Storylines", "", `<div class="row">${stories}</div>`, `<a href="#/storylines" class="small">All ${h.storylines.length}</a>`)}
        <section class="sec"><div class="sechead"><h2>New from your golfers</h2><span class="sub">${items.length} unwatched</span></div>
          <div class="chips">${HOME_FILTERS.map(([k, l]) => `<button class="chip ${k === kind ? "on" : ""}" data-kind="${k}" data-focus>${l}</button>`).join("")}</div>
          <div style="margin-top:10px">${grid(items, true)}</div></section>
        <p class="muted small" style="text-align:center;margin-top:24px">That's everything new. <a href="#/explore">Explore the library</a></p></div>`;
    const go = (n) => { i = (n + h.hero.length) % h.hero.length; $("#herobox").innerHTML = slide(i); bind(); };
    const bind = () => app.querySelectorAll("[data-dot]").forEach((b) => b.onclick = () => { go(Number(b.dataset.dot)); restart(); });
    let t; const restart = () => { clearInterval(t); if (!matchMedia("(prefers-reduced-motion: reduce)").matches && h.hero.length > 1) t = setInterval(() => go(i + 1), 7000); };
    bind(); restart();
    window.addEventListener("hashchange", () => clearInterval(t), { once: true });
    app.querySelectorAll("[data-kind]").forEach((b) => b.onclick = () => { sessionStorage.setItem("gw.kind", b.dataset.kind); GW_ROUTES.home(); });
    if (TV) app.querySelector(".hero .btn")?.focus();
  },

  // ---------- storylines ----------
  async storylines() {
    const [h, mp, m] = await Promise.all([api("/home"), api("/groupings?kind=multipart"), api("/map")]);
    app.innerHTML = `<div class="wrap page"><div class="eyebrow">Unofficial · found by Golf Watch</div><h1>Storylines</h1>
      <p class="muted">The same players meeting across videos and channels. Records stay hidden until you've watched.</p>
      ${h.storylines.map((st) => `<a class="li" href="#/group/${st.id}" data-focus style="${vars(st.skin)}">
        <span style="display:flex">${st.people.map((p, n) => `<span style="margin-left:${n ? -10 : 0}px">${av(p, 40)}</span>`).join("")}</span>
        <span class="grow"><b>${esc(st.name)}</b><span class="muted small">${st.meetings} meetings · ${st.channels} channels</span></span>
        ${st.new ? `<span class="badge">${st.new} unwatched</span>` : ""}<span class="veil">? – ?</span></a>`).join("")}
      ${sec("Who plays whom", `${m.edges.length} pairings`, `<a class="ft" href="#/map" data-focus style="${vars(BRAND)}min-height:110px"><div class="tex"></div><div class="lab">Open the connections map</div><div class="sub">Every player, every pairing, across all channels</div></a>`)}
      ${sec("Multi-part matches", "", mp.map((g) => `<a class="li" href="#/group/${g.id}" data-focus><span class="grow"><b>${esc(g.name.replace(/\s*[-|(]?\s*(part|pt\.?)\s*1\)?\.?\s*$/i, ""))}</b><span class="muted small">${g.videos} parts${g.confirmed ? "" : " · unconfirmed"}</span></span></a>`).join("") || `<div class="empty">None yet.</div>`)}</div>`;
  },

  async group(id) {
    const g = await api(`/story/${id}`);
    const [a, b] = g.skins; paint(a);
    const timeline = (vs) => `<div class="timeline">${vs.map((v, n) => `<a class="li" href="#/watch/${v.id}" data-focus style="${vars(v.skin)}"><span class="step">${n + 1}</span>
      <span class="grow"><b class="${v.masked ? "masked" : ""}">${esc(v.title)}</b><span class="muted small">${esc(v.channel)} · ${hms(v.duration_s)}</span></span>${v.finished ? `<span class="muted small">Watched</span>` : ""}</a>`).join("")}</div>`;
    app.innerHTML = heroBox(a, g.people.map((p) => p.ini).join("  "), `
      <div class="eyebrow" style="color:var(--text)">${g.official ? "Series" : "Rivalry"} · ${g.meetings} meetings · ${g.channels} channels</div>
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;margin-top:14px;max-width:420px">
        ${g.people.map((p, n) => `${n ? `<div style="text-align:center"><span class="veil" style="font-size:30px;padding:6px 14px">? – ?</span><br><button class="reveal" id="rev">Reveal record</button></div>` : ""}
        <a href="#/person/${p.id}" data-focus style="text-align:center;color:var(--text)">${av(p, 76)}<div class="display" style="font-size:24px;margin-top:8px">${esc(p.name.split(" ").pop().toUpperCase())}</div></a>`).join("")}</div>
      <div class="actions"><a class="btn ac" href="#/watch/${(g.series?.items[0] || g.rest[0])?.id}" data-focus>▶ Watch in order</a><span class="btn">${g.unwatched} unwatched</span></div>`,
      { split: b, h: 430, art: art({ seed: "g" + id, skin: a, faces: g.people, ids: [...(g.series?.items || []), ...(g.rest || [])].slice(0, 3).map((v) => v.id), kind: "story" }) }) + `<div class="wrap">
      ${g.series ? sec(esc(g.series.label), `Official series · ${g.series.items.length} matches`, timeline(g.series.items)) : ""}
      ${g.rest.length ? sec(g.series ? "Since then" : "Every meeting", "Grouped by Golf Watch", timeline(g.rest)) : ""}
      ${g.confirmed ? "" : `<div class="panel sec"><b>Is this right?</b><p class="muted small">Golf Watch found these by itself. Confirm or fix it in Review.</p><a class="btn ac" href="#/review" data-focus>Open Review</a></div>`}</div>`;
    $("#rev")?.addEventListener("click", () => toast("Records show once results are confirmed and you've watched them"));
  },

  // ---------- players ----------
  async people() {
    const m = await api("/map");
    app.innerHTML = `<div class="wrap page"><h1>Players</h1><p class="muted">Each player keeps one colour everywhere in the app.</p>
      <div class="tiles">${m.nodes.map((p) => `<a class="ft" href="#/person/${p.id}" data-focus style="${vars(p.skin)}min-height:150px"><div class="tex"></div>
        ${av(p, 52)}<div class="lab" style="margin-top:14px">${esc(p.name)}</div><div class="sub">${p.videos} videos · plays with ${m.edges.filter((e) => e.a === p.name || e.b === p.name).length}</div></a>`).join("")}</div>
      ${sec("Who plays whom", "", `<a class="btn ac" href="#/map" data-focus>Open the connections map</a>`)}</div>`;
  },

  async person(id) {
    const p = await api(`/player/${id}`);
    paint(p.skin);
    const max = Math.max(1, ...p.appearances.map((x) => x.videos));
    const hc = p.handicap.index != null ? p.handicap.index.toFixed(1) : "–";
    app.innerHTML = heroBox(p.skin, p.ini, `${av(p, 76)}
      <div class="eyebrow" style="color:var(--hi);margin-top:14px">Player</div><h1 style="font-size:58px;margin-top:2px">${esc(p.name.toUpperCase())}</h1>
      <div class="actions"><a class="btn ac" href="#/watch/${p.latest[0]?.id}" data-focus>▶ Latest</a></div>`, { h: 400, art: art({ seed: "p" + p.name, skin: p.skin, faces: [p], ids: p.latest.slice(0, 3).map((v) => v.id), kind: p.img ? "person" : "comp", label: p.ini }) }) + `<div class="wrap">
      <div class="stats" style="margin-top:6px"><div class="stat"><b>${p.videos}</b><span>videos with ${esc(p.name.split(" ")[0])}</span></div>
        <div class="stat"><b>${p.channels}</b><span>channels</span></div>
        <div class="stat"><b style="color:var(--ac)">${hc}</b><span>on-camera handicap${p.handicap.index == null ? `, needs ${p.handicap.needed} rounds` : ""}</span></div></div>
      ${sec("Plays most with", "", p.rivals.map((r) => `<a class="li" href="${r.group ? `#/group/${r.group}` : `#/person/${r.id}`}" data-focus>${av(r, 36)}
        <span class="grow"><b>${esc(r.name)}</b><span class="muted small">${r.meetings} shared videos${r.group ? " · storyline" : ""}</span></span><span class="veil">? – ?</span></a>`).join("") || `<div class="empty">No shared videos yet.</div>`)}
      ${p.plays.length ? sec("What they play", "", `<div class="chips wrap">${p.plays.map((f) => `<a class="chip" href="#/facet/${f.key}" data-focus>${esc(f.label)} <span class="n">${f.videos}</span></a>`).join("")}</div>`) : ""}
      ${sec("Appears on", "", `<div class="panel">${p.appearances.slice(0, 8).map((a) => `<div class="barrow"><span>${esc(a.channel)}</span><i style="width:${(a.videos / max * 100).toFixed(0)}%"></i><span class="muted">${a.videos}</span></div>`).join("")}</div>`)}
      ${sec("Latest", "", grid(p.latest, true))}</div>`;
  },

  // ---------- explore ----------
  async explore() {
    const [e, sg] = await Promise.all([api("/explore"), api("/suggested").catch(() => ({ channels: [], watching: [] }))]);
    const hiddenSg = JSON.parse(localStorage.getItem("gw.hiddenSuggest") || "[]");
    app.innerHTML = `<div class="wrap page"><h1>Explore</h1>
      <input id="q" data-focus placeholder="Filter formats, series, courses…" style="width:100%;height:46px;border-radius:14px;border:1px solid var(--line);background:var(--surface);padding:0 14px;margin-top:6px">
      <div id="ex">
      ${sec("By format", "what they're actually playing", `<div class="tiles">${e.formats.map((f) => ftile(`#/facet/${f.key}`, f.skin, f.label, `${f.videos} videos · ${f.channels} channels`)).join("")}</div>`)}
      ${sec("Series and universes", "official and found", e.series.map((x) => `<a class="li" href="${x.href}" data-focus data-name="${esc(x.label)}" style="${vars(x.skin)}">
        <span class="av" style="--pc:${x.skin.ac};--s:40px;border-radius:10px;font-size:13px">${esc(x.ab)}</span>
        <span class="grow"><b>${esc(x.label)}</b><span class="muted small">${esc(x.blurb || "")} · ${x.videos} videos</span></span>
        <span class="chip" style="border-color:${x.skin.ac};color:${x.skin.ac};font-size:10px;padding:3px 8px">${x.type.toUpperCase()}</span></a>`).join(""))}
      ${sec("Stakes and twists", "", `<div class="chips wrap">${e.stakes.map((s) => `<a class="chip" href="#/facet/${s.key}" data-focus data-name="${esc(s.label)}">${esc(s.label)} <span class="n">${s.videos}</span></a>`).join("")}</div>`)}
      ${sec("Where they played", `${e.courses.length} courses`, `<div class="row">${e.courses.map((c) => `<a class="ft" href="#/course/${c.id}" data-focus data-name="${esc(c.name)}" style="${vars(c.skin)}flex:0 0 190px;min-height:120px"><div class="tex ${texClass(c.skin)}"></div><div class="lab" style="font-size:18px;margin-top:40px">${esc(c.name.replace(/\s*\(.*\)/, ""))}</div><div class="sub">${c.videos} videos · ${esc(c.type)}</div></a>`).join("")}</div>`)}
      ${sec("Beyond the matches", "", `<div class="tiles">${e.beyond.map((b) => ftile(b.href, b.skin, b.label, `${b.videos.toLocaleString()} videos`)).join("")}</div>`)}
      ${sg.channels.filter((c) => !hiddenSg.includes(c.id)).length ? sec("Suggested channels", "found around your golfers, with the reason", sg.channels.filter((c) => !hiddenSg.includes(c.id)).map((c) => `<div class="panel" style="margin-top:8px" data-name="${esc(c.name)}">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:10px"><div><b>${esc(c.name)}</b><div class="muted small">${esc(c.reason)}</div></div>
        <span><a class="chip" href="https://www.youtube.com/channel/${c.id}" target="_blank" rel="noopener">On YouTube</a> <button class="chip" data-hidesg="${c.id}" data-focus>Not for me</button></span></div>
        <div class="row" style="margin-top:8px">${c.items.map((v) => card(v)).join("")}</div></div>`).join("")) : ""}
      ${sg.watching.length ? `<p class="muted small">Also watching: ${sg.watching.slice(0, 8).map((w) => `@${esc(w.handle)} (${w.videos})`).join(", ")}. They join the suggestions once they turn up in 3 videos.</p>` : ""}
      ${sec("How it all connects", "", `<a class="ft" href="#/map" data-focus style="${vars(BRAND)}min-height:110px"><div class="tex"></div><div class="lab">Who plays whom</div><div class="sub">The connections map, across every channel</div></a>`)}
      </div></div>`;
    app.querySelectorAll("[data-hidesg]").forEach((b) => b.onclick = () => {
      hiddenSg.push(b.dataset.hidesg); localStorage.setItem("gw.hiddenSuggest", JSON.stringify(hiddenSg)); b.closest(".panel").remove();
    });
    $("#q").oninput = (ev) => {
      const q = ev.target.value.trim().toLowerCase();
      app.querySelectorAll("#ex [data-name], #ex .ft").forEach((el) => { el.style.display = !q || (el.dataset.name || el.textContent).toLowerCase().includes(q) ? "" : "none"; });
    };
  },

  async facet(key) {
    const f = await api(`/facet/${key}`);
    paint(f.skin);
    const fam = f.family ? sec("The whole family", "", `<div class="stats" style="grid-template-columns:repeat(${f.family.length},minmax(0,1fr))">${f.family.map((x) =>
      `<a class="stat" href="#/facet/${x.key}" data-focus style="${x.on ? "border-color:var(--ac)" : ""};color:var(--text)"><b style="${x.on ? "color:var(--ac)" : ""}">${esc(x.label)}</b><span>${x.videos} · ${x.channels} ch</span></a>`).join("")}</div>`) : "";
    const max = Math.max(1, ...f.by_channel.map((c) => c.videos));
    const origin = f.original ? `<div class="panel" style="border-color:rgba(var(--rgb),.5)"><div style="display:flex;gap:12px;align-items:center">${av(f.original, 48)}
      <div><div class="eyebrow" style="color:var(--ac)">The original</div><b>${esc(f.original.name)} · ${f.original.videos} attempts</b></div></div></div>` : "";
    const mark = f.family ? (f.family.find((x) => x.on)?.label || "") : f.label.split(" ")[0];
    app.innerHTML = heroBox(f.skin, mark, `<div class="eyebrow" style="color:var(--hi)">${esc({ format: "Format", stakes: "Stakes and twists", series: f.family ? "Format · Break-X family" : "Series" }[f.group])}</div>
      <h1 style="font-size:60px;margin-top:4px">${esc(f.label.toUpperCase())}</h1><p class="meta">${esc(f.blurb)}</p>
      <div class="actions"><a class="btn ac" href="#/watch/${f.items[f.items.length - 1]?.id}" data-focus>Watch from the start</a></div>`, { h: 400, tex: "" }) + `<div class="wrap">
      <div class="stats"><div class="stat"><b>${f.videos}</b><span>videos</span></div><div class="stat"><b>${f.channels}</b><span>channels</span></div>
        <div class="stat"><b><span class="veil">??</span></b><span>best result, hidden</span></div></div>
      ${f.original || f.by_channel.length ? sec(f.original ? "Where it came from" : "Who plays it", f.original ? "The original, then everyone who picked it up" : "", `${origin}
        <div class="panel" style="margin-top:8px">${f.by_channel.slice(0, 12).map((c) => `<div class="barrow"><span>${esc(c.channel)}</span><i style="width:${(c.videos / max * 100).toFixed(0)}%;background:${c.skin.ac}"></i><span class="muted">${c.videos}</span></div>`).join("")}</div>`) : ""}
      ${fam}${sec("Every video", `${f.items.length} newest first`, grid(f.items))}</div>`;
  },

  async course(id) {
    const c = await api(`/course/${id}`);
    paint(c.skin);
    const holes = Object.keys(c.holes).map(Number);
    app.innerHTML = heroBox(c.skin, holes.length ? String(holes[holes.length - 1]) : "", `<div class="eyebrow" style="color:var(--hi)">Course · ${esc(c.country || "")} · ${esc(c.type)}</div>
      <h1 style="font-size:54px;margin-top:4px">${esc(c.name.replace(/\s*\(.*\)/, "").toUpperCase())}</h1><p class="meta">${esc(c.name.match(/\((.*)\)/)?.[1] || "")}${c.name.includes("(") ? " · " : ""}${c.videos} videos · ${c.channels} channels</p>
      <div class="chips"><span class="chip on">Creator rounds · ${c.counts.rounds}</span><span class="chip">Course vlogs · ${c.counts.vlogs}</span><span class="chip">Tour · ${c.counts.tour}</span>
      ${c.lat ? `<a class="chip" href="https://www.openstreetmap.org/?mlat=${c.lat}&mlon=${c.lon}#map=15/${c.lat}/${c.lon}" target="_blank" rel="noopener">Map</a>` : ""}</div>`, { h: 400 }) + `<div class="wrap">
      ${sec("Play it hole by hole", "every creator's version of the same hole", `<div class="holes">${Array.from({ length: 18 }, (_, i) => i + 1).map((h) =>
        `<button data-h="${h}" data-focus class="${holes.includes(h) ? "has" : ""}" ${holes.includes(h) ? "" : "disabled"}>${h}</button>`).join("")}</div>
        <div id="holeclips" style="margin-top:10px">${holes.length ? "" : `<div class="empty">Hole jumps appear when videos here mark holes in their chapters.</div>`}</div>`)}
      ${c.links.length ? `<div class="panel sec" style="border-style:dashed"><b>Connected:</b> ${c.links.map((l) => `<a href="#/facet/${l.key}">${esc(l.label)}</a> was played here on ${l.videos} videos`).join("; ")}.</div>` : ""}
      ${c.rounds.length ? sec("Creators who've played it", "", grid(c.rounds)) : ""}
      ${sec("Everything here", c.top_channel ? `${c.top_channel[1]} from ${esc(c.top_channel[0])}` : "", grid(c.all))}
      ${c.similar.length ? sec("Similar courses", "", `<div class="chips wrap">${c.similar.map((x) => `<a class="chip" href="#/course/${x.id}" data-focus>${esc(x.name.replace(/\s*\(.*\)/, ""))} <span class="n">${x.videos}</span></a>`).join("")}</div>`) : ""}</div>`;
    app.querySelectorAll("[data-h]").forEach((b) => b.onclick = () => {
      app.querySelectorAll("[data-h]").forEach((x) => x.classList.toggle("on", x === b));
      const clips = c.holes[b.dataset.h] || [];
      $("#holeclips").innerHTML = `<div class="panel"><div class="display" style="font-size:22px">${b.dataset.h}</div>${clips.map((k) => `<a class="li" style="margin-top:8px" href="#/watch/${k.video_id}?t=${Math.floor(k.start)}" data-focus><span class="grow"><b>${esc(k.channel)}</b><span class="muted small">${esc(k.title)}</span></span><span style="color:var(--ac)">from ${hms(k.start)}</span></a>`).join("")}</div>`;
    });
  },

  // ---------- competitions: seasons -> events -> numbered episodes, from every channel ----------
  async competition(id, qs) {
    const c = await api(`/competition/${id}`);
    paint(c.skin);
    const want = Number(new URLSearchParams(qs || "").get("s")) || c.season_list[c.season_list.length - 1]?.id;
    const all = c.season_list.flatMap((s) => s.events.flatMap((e) => e.episodes));
    const watched = all.filter((e) => e.card.finished).length;
    const firstUnwatched = (s) => s.events.flatMap((e) => e.episodes).find((e) => !e.card.finished) || s.events[0]?.episodes[0];
    const epRow = (e, i) => `<div class="eprow${e.card.finished ? " done" : ""}">
        <a class="epn" href="#/watch/${e.card.id}" data-focus aria-label="${esc(e.label)}"><span>${esc(e.label === "Finale" ? "F" : (e.label.match(/\d+/)?.[0] || String(i + 1)))}</span></a>
        <a class="epthumb" href="#/watch/${e.card.id}" tabindex="-1" style="background-image:url(https://i.ytimg.com/vi/${e.card.id}/mqdefault.jpg)">${e.card.finished ? `<i class="tick">✓</i>` : ""}${e.card.progress ? `<i class="pbar" style="width:${Math.round(e.card.progress * 100)}%"></i>` : ""}</a>
        <div class="grow"><div class="eyebrow" style="color:var(--ac)">${esc(e.label)}</div>
          <a href="#/watch/${e.card.id}" class="eptitle ${e.card.masked ? "masked" : ""}">${esc(e.card.title)}</a>
          <div class="muted small">${esc(e.card.channel)} · ${hms(e.card.duration_s)}${e.also_on.length ? ` · also on ${e.also_on.map((a) => `<a href="#/watch/${a.id}">${esc(a.channel)}</a>`).join(", ")}` : ""}</div></div></div>`;
    const missRow = (m) => `<div class="eprow missing"><span class="epn"><span>${esc(m.match(/\d+/)?.[0] || "?")}</span></span><div class="grow"><div class="eyebrow">${esc(m)}</div><div class="muted small">Not found yet. It's added automatically when it appears on any channel.</div></div></div>`;
    const seasonBody = (s) => `${s.events.map((ev) => `<div class="sec"><div class="sechead"><h2>${esc(ev.name || "Episodes")}</h2><span class="sub">${ev.episodes.length} episode${ev.episodes.length === 1 ? "" : "s"}</span></div>
        ${[...ev.episodes.map(epRow), ...ev.missing.map(missRow)].sort((a, b) => (Number(a.match(/class="epn"[^>]*><span>(\d+)/)?.[1]) || 98) - (Number(b.match(/class="epn"[^>]*><span>(\d+)/)?.[1]) || 98)).join("")}</div>`).join("")}
      ${s.extras.length ? sec("Around it", "vlogs, reactions, recaps and podcasts from everyone else", `<div id="extras">${grid(s.extras.slice(0, 12))}</div>
        ${s.extras.length > 12 ? `<button class="btn" id="moreex" data-focus style="margin-top:10px">Show all ${s.extras.length}</button>` : ""}`) : ""}`;
    app.innerHTML = heroBox(c.skin, c.ab, `<div class="eyebrow" style="color:var(--ac)">Competition${c.universe_id ? ` · <a href="#/universe/${c.universe_id}" style="color:inherit">universe</a>` : ""}</div>
      <h1 style="font-size:54px;margin-top:4px">${esc(c.name.toUpperCase())}</h1><p class="meta">${esc(c.blurb)}</p>
      <div class="actions"><a class="btn ac" id="inorder" href="#" data-focus>${watched ? "Carry on in order" : "Watch in order"}</a></div>`, { h: 400, art: art({ seed: "c" + c.id, skin: c.skin, ids: c.season_list.flatMap((x) => x.events.flatMap((ev) => ev.episodes.map((e) => e.card.id))).reverse().slice(0, 5), kind: "hero", label: c.ab }) }) + `<div class="wrap">
      <div class="stats" style="grid-template-columns:repeat(4,minmax(0,1fr))"><div class="stat"><b>${c.seasons}</b><span>season${c.seasons === 1 ? "" : "s"}</span></div><div class="stat"><b>${c.episodes}</b><span>episodes</span></div>
        <div class="stat"><b>${watched}/${all.length}</b><span>watched</span></div><div class="stat"><b>${c.channels.length}</b><span>channels</span></div></div>
      ${c.season_list.length > 1 ? `<div class="chips" style="margin-top:14px">${c.season_list.map((s) => `<button class="chip${s.id === want ? " on" : ""}" data-s="${s.id}" data-focus>${esc(s.name)}</button>`).join("")}</div>` : ""}
      <div id="season"></div></div>`;
    const show = (sid) => {
      const s = c.season_list.find((x) => x.id === sid) || c.season_list[c.season_list.length - 1];
      $("#season").innerHTML = seasonBody(s);
      app.querySelectorAll("[data-s]").forEach((b) => b.classList.toggle("on", Number(b.dataset.s) === s.id));
      $("#moreex")?.addEventListener("click", (e) => { $("#extras").innerHTML = grid(s.extras); e.target.remove(); });
      const f = firstUnwatched(s);
      $("#inorder").href = f ? `#/watch/${f.card.id}` : "#";
    };
    app.querySelectorAll("[data-s]").forEach((b) => b.onclick = () => show(Number(b.dataset.s)));
    show(want);
  },

  async universe(id) {
    const u = await api(`/universe/${id}`);
    paint(u.skin);
    app.innerHTML = heroBox(u.skin, u.name.split(" ")[0], `<div class="eyebrow" style="color:var(--ac)">Universe${u.enabled ? "" : " · switched off"}</div>
      <h1 style="font-size:54px;margin-top:4px">${esc(u.name.toUpperCase())}</h1><p class="meta">${esc(u.channels.join(", "))}</p>`, { h: 380 }) + `<div class="wrap">
      ${u.competitions?.length ? sec("Competitions", "every season, event and episode, in order", u.competitions.map(compLi).join("")) : ""}
      ${u.finales.length ? sec("Finales", "", grid(u.finales)) : ""}${sec("Everything", "", grid(u.items))}</div>`;
  },

  async feed(kind) {
    const f = await api(`/feed2?${kind === "uk" ? "region=UK" : `kind=${kind}`}`);
    const label = { uk: "UK creators", course_vlog: "Course vlogs", podcast: "Podcasts" }[kind] || kind;
    app.innerHTML = `<div class="wrap page"><h1>${esc(label)}</h1>${grid(f.items)}</div>`;
  },

  // ---------- connections map: lights up in the selected player's colour ----------
  async map(sel) {
    const m = await api("/map");
    const W = 1000, H = 600, N = m.nodes;
    // a small force layout, seeded on a circle so it is the same every time
    N.forEach((n, i) => { const a = i / N.length * Math.PI * 2; n.x = W / 2 + Math.cos(a) * 260; n.y = H / 2 + Math.sin(a) * 200; });
    const by = Object.fromEntries(N.map((n) => [n.name, n]));
    for (let it = 0; it < 300; it++) {
      for (const a of N) for (const b of N) if (a !== b) { const dx = a.x - b.x, dy = a.y - b.y, d = Math.max(30, Math.hypot(dx, dy)), f = 16000 / (d * d); a.x += dx / d * f; a.y += dy / d * f; }
      for (const e of m.edges) { const a = by[e.a], b = by[e.b]; const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1, f = (d - 220) * 0.01 * Math.min(3, 1 + e.n / 10); a.x += dx / d * f; a.y += dy / d * f; b.x -= dx / d * f; b.y -= dy / d * f; }
      for (const n of N) { n.x = Math.max(70, Math.min(W - 70, n.x)); n.y = Math.max(50, Math.min(H - 50, n.y)); }
    }
    let cur = sel ? decodeURIComponent(sel) : N[0]?.name;
    const draw = () => {
      const p = by[cur]; paint(p.skin);
      const mine = m.edges.filter((e) => e.a === cur || e.b === cur).sort((x, y) => y.n - x.n);
      const maxN = Math.max(...m.edges.map((e) => e.n));
      $("#mapbox").innerHTML = `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">${m.edges.map((e) => {
        const a = by[e.a], b = by[e.b], on = e.a === cur || e.b === cur;
        return `<line x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" stroke="${on ? p.skin.ac : "#33443A"}" stroke-opacity="${on ? 1 : .5}" stroke-width="${1.5 + e.n / maxN * 9}" stroke-linecap="round"/>`;
      }).join("")}</svg>${N.map((n) => `<button class="node" data-focus data-n="${esc(n.name)}" style="left:${n.x / W * 100}%;top:${n.y / H * 100}%;--pc:${n.skin.ac};--ring:${n.name === cur ? "7px" : "0px"}">${av(n, 36 + Math.min(n.degree, 40) / 2)}<span>${esc(n.name)}</span></button>`).join("")}`;
      $("#side").innerHTML = `<div style="display:flex;gap:12px;align-items:center">${av(p, 56)}<div><div class="display" style="font-size:28px">${esc(cur.toUpperCase())}</div><div class="muted small">${mine.reduce((t, e) => t + e.n, 0)} shared videos with ${mine.length} players</div></div></div>
        <div class="eyebrow" style="margin:16px 0 8px">Plays most with</div>${mine.slice(0, 8).map((e) => { const o = by[e.a === cur ? e.b : e.a];
          return `<a class="li" href="${e.group ? `#/group/${e.group}` : `#/person/${o.id}`}" data-focus>${av(o, 32)}<span class="grow"><b>${esc(o.name)}</b>${e.group ? `<span class="muted small">storyline</span>` : ""}</span><span class="num">${e.n}</span></a>`; }).join("")}
        <a class="btn ac" style="margin-top:12px" href="#/person/${p.id}" data-focus>Open ${esc(cur.split(" ")[0])}'s page</a>`;
      app.querySelectorAll("[data-n]").forEach((b) => b.onclick = () => { cur = b.dataset.n; history.replaceState(null, "", `#/map/${encodeURIComponent(cur)}`); draw(); });
    };
    app.innerHTML = `<div class="wrap page"><div class="eyebrow">Explore · connections</div><h1>Who plays whom</h1><p class="muted">Lines are shared videos across all channels. Thicker means more. Pick a player.</p>
      <div style="display:grid;gap:14px;grid-template-columns:minmax(0,1fr)" class="mapgrid"><div class="map" id="mapbox"></div><div class="panel" id="side"></div></div></div>
      <style>@media (min-width:1000px){.mapgrid{grid-template-columns:minmax(0,1fr) 320px!important}}</style>`;
    draw();
  },
});

// ---------- sign in (cloud server only): claim a new server, or join with a code from a signed-in device ----------
window.GW_SIGNIN = async () => {
  if (window.GW_SIGNING) return; window.GW_SIGNING = true;
  paint(BRAND);
  const st = await fetch("/api/auth/status", { credentials: "same-origin" }).then((r) => r.json()).catch(() => ({}));
  const guess = /Android/.test(navigator.userAgent) ? (TV ? "TV" : "Phone") : /Windows/.test(navigator.userAgent) ? "PC" : "Device";
  app.innerHTML = `<div class="hero" style="${vars(BRAND)}min-height:100vh;margin-top:-64px"><div class="tex drift"></div><div class="scrim"></div>
    <div class="body" style="max-width:460px">
      <div class="eyebrow" style="color:var(--hi)">Golf Watch</div>
      <h1 style="font-size:52px;margin-top:6px">${st.claimable ? "SET UP THIS GOLF WATCH" : "ADD THIS DEVICE"}</h1>
      <p class="meta">${st.claimable ? "This is a new Golf Watch server. Claim it for this device; you add your other devices from Settings." : "On a device that's already signed in, open Settings, then Devices, and press Show a code. Type it here."}</p>
      <div class="panel" style="margin-top:16px">
        <label class="small muted" for="dname">Name for this device</label>
        <input id="dname" data-focus value="${esc(localStorage.getItem("gw.devname") || guess)}" style="width:100%;height:46px;border-radius:12px;border:1px solid var(--line);background:var(--bg);padding:0 12px;margin:6px 0 12px">
        ${st.claimable ? "" : `<label class="small muted" for="dcode">Code</label>
        <input id="dcode" data-focus inputmode="numeric" autocomplete="one-time-code" maxlength="7" placeholder="123 456" style="width:100%;height:56px;border-radius:12px;border:1px solid var(--line);background:var(--bg);padding:0 12px;margin:6px 0 12px;font:800 28px var(--display);letter-spacing:4px">`}
        <button class="btn ac" id="go" data-focus style="width:100%;justify-content:center">${st.claimable ? "Claim it" : "Add this device"}</button>
        <p class="small" id="err" style="color:#FFB3B3;min-height:18px;margin:10px 0 0"></p>
      </div></div></div>`;
  document.body.classList.add("signin");
  const go = async () => {
    const name = $("#dname").value.trim() || guess; localStorage.setItem("gw.devname", name);
    const body = st.claimable ? { name } : { name, code: ($("#dcode").value || "").replace(/\D/g, "") };
    const r = await fetch(`/api/auth/${st.claimable ? "claim" : "pair"}`, { method: "POST", credentials: "same-origin", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
    if (r.ok) { window.GW_SIGNING = false; document.body.classList.remove("signin"); location.hash = "#/"; location.reload(); return; }
    $("#err").textContent = (await r.json().catch(() => ({}))).detail || "That didn't work. Try again.";
  };
  $("#go").onclick = go;
  $("#dcode")?.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); });
  ($("#dcode") || $("#go")).focus();
};
