// Library pages (iterations 5-7). Uses helpers from app.js: $, app, esc, api, hms, card, toast, TV.
const list = (cards) => `<div class="list">${cards.map(card).join("") || `<p class="muted">Nothing here yet.</p>`}</div>`;

window.GW_ROUTES = {
  async library() {
    const [rev] = await Promise.all([api("/review")]);
    const tile = (href, name, sub) => `<a class="tile" href="${href}" data-focus><b>${name}</b><span class="muted small">${sub}</span></a>`;
    app.innerHTML = `<h1>Library</h1><div class="tiles">
      ${tile("#/storylines", "Storylines", "Matches across videos and channels")}
      ${tile("#/tour", "Tour this week", "Highlights, full rounds, interviews")}
      ${tile("#/lessons", "Lessons", "By fault or skill, shared with Flagline")}
      ${tile("#/courses", "Courses", "Every video at a course, hole by hole")}
      ${tile("#/gear", "Gear and my bag", "Videos on the clubs you use or follow")}
      ${tile("#/playlists", "Range playlists", "Clips to take to the range")}
      ${tile("#/review", "Review", `${rev.length} waiting`)}
      ${tile("#/channels", "Channels", "UK creators, universes, on or off")}</div>`;
  },

  async courses() {
    const cs = await api("/courses");
    app.innerHTML = `<h1>Courses</h1><div class="list">${cs.filter((c) => c.videos).map((c) =>
      `<a class="panel" href="#/course/${c.id}" data-focus><b>${esc(c.name)}</b><div class="muted small">${esc(c.country || "")} · ${c.videos} videos</div></a>`).join("")}</div>
      <p class="muted small">${cs.filter((c) => !c.videos).length} more courses with no videos yet. Add courses in seeds/courses.json.</p>`;
  },

  async course(id) {
    const c = await api(`/courses/${id}`);
    const holes = Object.keys(c.holes).map(Number);
    app.innerHTML = `<h1>${esc(c.name)}</h1><p class="muted">${esc(c.country || "")}${c.lat ? ` · <a href="https://www.openstreetmap.org/?mlat=${c.lat}&mlon=${c.lon}#map=15/${c.lat}/${c.lon}" target="_blank" rel="noopener">map</a>` : ""}</p>
      <h2>Jump to a hole</h2>
      <div class="holes">${Array.from({ length: 18 }, (_, i) => i + 1).map((h) =>
        `<button data-h="${h}" data-focus class="${holes.includes(h) ? "has" : ""}" ${holes.includes(h) ? "" : "disabled"}>${h}</button>`).join("")}</div>
      <div id="holeclips">${holes.length ? `<p class="muted small">Pick a hole to see it played in every video that marks it.</p>` : `<p class="muted small">No hole chapters yet: they come from timestamps in video descriptions (run <code>python -m gw details</code>, then <code>courses</code>).</p>`}</div>
      <h2>Videos here</h2>${list(c.videos)}`;
    app.querySelectorAll("[data-h]").forEach((b) => b.onclick = () => {
      app.querySelectorAll("[data-h]").forEach((x) => x.classList.toggle("on", x === b));
      const clips = c.holes[b.dataset.h] || [];
      $("#holeclips").innerHTML = `<div class="parts">${clips.map((k) => {
        const v = c.videos.find((x) => x.id === k.video_id);
        return `<a href="#/watch/${k.video_id}?t=${Math.floor(k.start)}" data-focus>${esc(v ? v.title : k.video_id)} <span class="muted small">${esc(k.channel)} · from ${hms(k.start)}</span></a>`;
      }).join("")}</div>`;
    });
  },

  async gear() {
    const ps = await api("/products");
    const row = (p) => `<a class="panel" href="#/product/${p.id}" data-focus style="display:flex;justify-content:space-between;gap:8px">
      <span><b>${esc(p.name)}</b> <span class="muted small">${esc(p.category || "")}</span></span><span class="muted">${p.videos}</span></a>`;
    const bag = ps.filter((p) => p.in_my_bag), followed = ps.filter((p) => !p.in_my_bag && p.followed),
      models = ps.filter((p) => !p.in_my_bag && !p.followed && p.category !== "brand"), brands = ps.filter((p) => p.category === "brand" && p.videos);
    app.innerHTML = `<h1>Gear</h1>
      <h2>My bag</h2>${bag.map(row).join("") || "<p class='muted'>Nothing marked yet.</p>"}
      ${followed.length ? `<h2>Following</h2>${followed.map(row).join("")}` : ""}
      <h2>Launch monitors and models</h2>${models.map(row).join("")}
      <h2>Brands</h2><div class="list">${brands.map(row).join("")}</div>`;
  },

  async product(id, q) {
    const hideSp = q.get("nosp") === "1";
    const p = await api(`/products/${id}?include_sponsored=${!hideSp}`);
    app.innerHTML = `<div class="header"><h1>${esc(p.name)}</h1>
        <button class="chip ${p.followed ? "on" : ""}" id="fol" data-focus>${p.followed ? "Following" : "Follow"}</button></div>
      <p class="muted">${esc(p.brand || "")} · ${esc(p.category || "")}${p.in_my_bag ? " · in my bag" : ""}</p>
      <div class="chips"><a class="chip ${hideSp ? "" : "on"}" href="#/product/${id}" data-focus>All</a>
        <a class="chip ${hideSp ? "on" : ""}" href="#/product/${id}?nosp=1" data-focus>Not sponsored</a></div>
      <div class="list">${p.videos.map((v) => card(v).replace('<div class="meta">', `<div class="meta">${v.sponsored ? '<span class="badge sp">sponsored</span> ' : ""}`)).join("") || "<p class='muted'>No videos mention it yet.</p>"}</div>`;
    $("#fol").onclick = async () => { await api(`/products/${id}?followed=${!p.followed}`, { method: "PUT" }); GW_ROUTES.product(id, q); };
  },

  async lessons(tag) {
    const data = await api(tag ? (tag.startsWith("fault:") ? `/lessons?fault=${tag.slice(6)}` : `/lessons?tag=${encodeURIComponent(tag)}`) : "/lessons");
    const faults = data.tags.filter((t) => t.tag.startsWith("fault:")), skills = data.tags.filter((t) => t.tag.startsWith("skill:"));
    const chip = (t) => `<a class="chip ${t.tag === tag ? "on" : ""}" href="#/lessons/${t.tag}" data-focus>${esc(t.label)} <span class="muted small">${t.videos}</span></a>`;
    app.innerHTML = `<h1>Lessons</h1>
      <h2>Fix a fault</h2><div class="chips" style="flex-wrap:wrap">${faults.map(chip).join("")}</div>
      <h2>Work on a skill</h2><div class="chips" style="flex-wrap:wrap">${skills.map(chip).join("")}</div>
      ${data.videos ? list(data.videos) : `<p class="muted">Pick a fault or skill. Flagline's swing analyser opens this page on the fault it finds.</p>`}`;
  },

  async tour() {
    const cats = await api("/tour/week");
    app.innerHTML = `<h1>Tour this week</h1>${cats.map((c) => `<h2>${esc(c.label)}</h2><div class="row">${c.videos.map(card).join("")}</div>`).join("") || "<p class='muted'>No tour videos yet.</p>"}`;
  },

  async playlists() {
    const ls = await api("/playlists");
    app.innerHTML = `<div class="header"><h1>Range playlists</h1><button class="primary" id="newpl" data-focus>New playlist</button></div>
      ${ls.map((l) => `<a class="panel" href="#/playlist/${l.id}" data-focus style="display:block"><b>${esc(l.name)}</b><div class="muted small">${l.items} clips</div></a>`).join("") || "<p class='muted'>Add clips from any video with “Add this moment”.</p>"}`;
    $("#newpl").onclick = async () => { const n = prompt("Playlist name", "Range session"); if (n) { await api(`/playlists?name=${encodeURIComponent(n)}`, { method: "POST" }); GW_ROUTES.playlists(); } };
  },

  async playlist(id) {
    const p = await api(`/playlists/${id}`);
    app.innerHTML = `<div class="header"><h1>${esc(p.name)}</h1>${p.items.length ? `<a class="chip on" href="#/watch/${p.items[0].video_id}?pl=${p.id}&i=0" data-focus>Play all</a>` : ""}</div>
      <div class="parts">${p.items.map((i, n) => `<div class="panel" style="display:flex;justify-content:space-between;gap:8px;align-items:center">
        <a href="#/watch/${i.video_id}?pl=${p.id}&i=${n}" data-focus>${esc(i.title)} <span class="muted small">${esc(i.channel)}${i.start != null ? ` · ${hms(i.start)}–${hms(i.end)}` : " · whole video"}</span></a>
        <button data-del="${i.id}" data-focus>Remove</button></div>`).join("") || "<p class='muted'>Empty.</p>"}</div>`;
    app.querySelectorAll("[data-del]").forEach((b) => b.onclick = async () => { await api(`/playlists/${id}/items/${b.dataset.del}`, { method: "DELETE" }); GW_ROUTES.playlist(id); });
  },

  async channels() {
    const [cs, us] = await Promise.all([api("/channels"), api("/universes")]);
    const uopt = (sel) => `<option value="">No universe</option>${us.map((u) => `<option value="${u.id}" ${u.id === sel ? "selected" : ""}>${esc(u.name)}</option>`).join("")}`;
    app.innerHTML = `<h1>Channels</h1><p class="muted small">${cs.filter((c) => !c.resolved).length ? "Some channels still need <code>python -m gw resolve-channels</code> before new uploads arrive." : ""}</p>
      <div class="panel"><table>${cs.map((c) => `<tr data-c="${esc(c.id)}"><td><b>${esc(c.name)}</b><div class="muted small">${c.videos} videos · ${esc(c.group)}</div></td>
        <td><button class="chip ${c.region === "UK" ? "on" : ""}" data-uk data-focus>UK</button></td>
        <td><select data-uni data-focus>${uopt(c.universe_id)}</select></td>
        <td><button class="chip ${c.enabled ? "on" : ""}" data-en data-focus>${c.enabled ? "On" : "Off"}</button></td></tr>`).join("")}</table></div>`;
    const put = (id, body) => api(`/channels/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(body) });
    app.querySelectorAll("tr[data-c]").forEach((tr) => {
      const id = tr.dataset.c;
      $("[data-uk]", tr).onclick = async (e) => { const on = !e.target.classList.contains("on"); await put(id, { region: on ? "UK" : "" }); e.target.classList.toggle("on", on); };
      $("[data-en]", tr).onclick = async (e) => { const on = !e.target.classList.contains("on"); await put(id, { enabled: on }); e.target.classList.toggle("on", on); e.target.textContent = on ? "On" : "Off"; };
      $("[data-uni]", tr).onchange = (e) => put(id, { universe_id: e.target.value ? Number(e.target.value) : null });
    });
  },
};
window.GW_ROUTES["lessons-text"] = async (text) => {
  const data = await api(`/lessons?text=${encodeURIComponent(text)}`);
  app.innerHTML = `<h1>Lessons for this fault</h1><p class="muted">“${esc(text)}”</p>${data.videos?.length ? list(data.videos) : "<p class='muted'>No matching lessons yet.</p>"}
    <p><a class="chip" href="#/lessons" data-focus>All faults and skills</a></p>`;
};
window.GW_ROUTES.group = async (id) => {
  const g = await api(`/groupings/${id}`);
  app.innerHTML = `<h1>${esc(g.name)}</h1><p class="muted">${esc(g.kind)}${g.official ? "" : " · unofficial"}${g.confirmed ? "" : " · unconfirmed"}</p>
    <div class="parts">${g.items.map((i, n) => `<a href="#/watch/${i.video.id}" data-focus>${esc(i.label || `${n + 1}.`)} ${esc(i.video.title)} <span class="muted small">${esc(i.video.channel)}</span></a>`).join("")}</div>`;
};
