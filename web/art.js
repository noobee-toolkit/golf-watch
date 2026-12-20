// Golf Watch artwork: covers drawn in the browser from each thing's own colours, its real thumbnails and its players' pictures.
// Built on two looks: duotone photos (A) and generative course contours (B), mixed into several layouts so cards don't repeat.
// art({seed, skin, ids, faces, img, kind, label}) -> HTML layers for a positioned box (class "art").
(function () {
  const yt = (id, q = "hqdefault") => `https://i.ytimg.com/vi/${id}/${q}.jpg`;
  const OE = `onerror="if(this.src.includes('maxres')){this.src=this.src.replace('maxresdefault','hqdefault')}else{this.style.display='none'}"`;
  const ytx = (id) => `${yt(id, "maxresdefault")}" ${OE} x="`;
  function rnd(seed) {
    let h = 2166136261;
    for (const c of String(seed)) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
    return () => ((h = Math.imul(h ^ (h >>> 15), 2246822507) ^ Math.imul(h ^ (h >>> 13), 3266489909)) >>> 0) / 4294967296;
  }
  let uid = 0;

  // ---- generative course: interlocking contour rings, a shot line from tee to flag, yardage ticks ----
  function course(seed, k, { dense = 1, flag = true, line = true, op = 1 } = {}) {
    const r = rnd(seed + "c"), W = 400, H = 250, id = "a" + uid++;
    const hills = Array.from({ length: 2 + Math.floor(r() * 2) }, () => ({ x: W * (0.15 + r() * 0.7), y: H * (0.15 + r() * 0.7), s: 0.7 + r() * 0.7, p: r() * 6 }));
    let rings = "";
    hills.forEach((h, hi) => {
      const n = Math.round((7 + r() * 6) * dense);
      for (let i = 0; i < n; i++) {
        const rad = (10 + i * (11 + r() * 4)) * h.s, pts = [];
        for (let a = 0; a <= 360; a += 10) {
          const t = (a * Math.PI) / 180, w = 1 + 0.16 * Math.sin(t * 3 + h.p + i * 0.5) + 0.07 * Math.sin(t * 5 - i);
          pts.push(`${(h.x + Math.cos(t) * rad * w * 1.45).toFixed(1)},${(h.y + Math.sin(t) * rad * w).toFixed(1)}`);
        }
        const major = i % 4 === 0;
        rings += `<polyline points="${pts.join(" ")}" fill="none" stroke="${major ? k.hi : k.ac}" stroke-opacity="${((major ? 0.7 : 0.42) - i * 0.022).toFixed(2)}" stroke-width="${major ? 1.6 : 0.8}"/>`;
      }
      if (hi === 0 && r() < 0.6) rings += `<ellipse cx="${h.x}" cy="${h.y}" rx="${16 * h.s * 1.45}" ry="${16 * h.s}" fill="${k.ac}" fill-opacity=".18"/>`;
    });
    const tee = { x: W * (0.08 + r() * 0.2), y: H * (0.75 + r() * 0.18) }, pin = hills[0];
    const c1 = { x: (tee.x + pin.x) / 2 + (r() - 0.5) * 160, y: (tee.y + pin.y) / 2 - 40 - r() * 60 };
    let extra = "";
    if (line) {
      extra += `<path d="M${tee.x},${tee.y} Q${c1.x},${c1.y} ${pin.x},${pin.y}" fill="none" stroke="${k.hi}" stroke-width="1.4" stroke-dasharray="3 5" stroke-opacity=".85"/>`;
      extra += `<circle cx="${tee.x}" cy="${tee.y}" r="3.2" fill="${k.hi}"/>`;
      for (let i = 1; i < 4; i++) {
        const t = i / 4, x = (1 - t) ** 2 * tee.x + 2 * (1 - t) * t * c1.x + t * t * pin.x, y = (1 - t) ** 2 * tee.y + 2 * (1 - t) * t * c1.y + t * t * pin.y;
        extra += `<text x="${x + 6}" y="${y - 4}" fill="${k.hi}" fill-opacity=".6" font-size="7" font-family="Inter,sans-serif">${[150, 100, 50][i - 1]}</text><circle cx="${x}" cy="${y}" r="1.6" fill="${k.hi}" fill-opacity=".7"/>`;
      }
    }
    if (flag) extra += `<g transform="translate(${pin.x},${pin.y})"><line y2="-30" stroke="${k.hi}" stroke-width="1.8"/><path d="M0,-30 L17,-25 L0,-20Z" fill="${k.ac}"/><circle r="3.6" fill="${k.hi}"/></g>`;
    return `<svg class="cv" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid slice" style="opacity:${op}"><defs><radialGradient id="${id}" cx="${pin.x / W}" cy="${pin.y / H}" r=".9"><stop offset="0" stop-color="${k.s2}"/><stop offset="1" stop-color="${k.s1}"/></radialGradient></defs><rect width="100%" height="100%" fill="url(#${id})"/>${rings}${extra}</svg>`;
  }
  const lines = (seed, k, op) => course(seed, { ...k, s1: "transparent", s2: "transparent" }, { dense: 0.8, flag: false, line: false, op })
    .replace(/<defs>.*?<\/defs><rect[^>]*\/>/, "");

  // ---- duotone photo: our colours over a real thumbnail ----
  const duo = (id, k, { pos = "center", glow = true, src, side } = {}) => `<div class="duo${side ? " side" : ""}" style="background:${side ? "transparent" : k.s1}">
    <img loading="lazy" alt="" style="object-position:${pos}" ${src ? OE + ` src="${src}"` : `src="${ytx(id)}"`}>
    <i class="wash" style="background:linear-gradient(155deg,${k.ac} 0%,${k.s1} 72%)"></i>${glow ? `<i class="glow" style="background:radial-gradient(circle at 82% 12%,${k.hi},transparent 58%)"></i>` : ""}</div>`;
  const grain = `<i class="grain"></i>`;
  const halftone = (k, ang) => `<i class="ht" style="--dot:${k.hi};--ang:${ang}deg"></i>`;

  const LAYOUTS = {
    // A + faint course lines over the photo
    duo: (o, r) => o.kind === "hero" ? duo(o.ids[0], o.skin, { pos: `${30 + r() * 40}% 30%` }) + lines(o.seed, o.skin, 0.35) + grain
      : course(o.seed, o.skin, { dense: 0.8, flag: false }) + duo(o.ids[0], o.skin, { side: true, pos: "70% 30%" }) + grain,
    // photo on one side, course on the other, a bright seam between
    split: (o, r) => {
      const a = 48 + r() * 18, b = a + (r() < 0.5 ? -14 : 14);
      return course(o.seed, o.skin, { dense: 0.9 }) + `<div class="clip" style="clip-path:polygon(0 0,${a}% 0,${b}% 100%,0 100%)">${duo(o.ids[0], o.skin)}</div>
        <svg class="seam" viewBox="0 0 100 100" preserveAspectRatio="none"><line x1="${a}" y1="0" x2="${b}" y2="100" stroke="${o.skin.hi}" stroke-width=".6" vector-effect="non-scaling-stroke"/></svg>` + grain;
    },
    // B, improved: the course, with the newest episodes pinned on it
    topo: (o, r) => {
      const n = Math.min(o.ids.length, r() < 0.5 ? 2 : 1), rot = (r() - 0.5) * 8;
      return course(o.seed, o.skin, { dense: 1.1 }) + o.ids.slice(0, n).map((id, i) =>
        `<div class="inset" style="right:${6 + i * 20}%;top:${10 + i * 26}%;width:${40 - i * 8}%;transform:rotate(${(rot + i * 6).toFixed(1)}deg);z-index:${3 - i}">${duo(id, o.skin, { glow: false })}</div>`).join("") + grain;
    },
    // A with a print halftone and a big outlined mark
    halftone: (o, r) => (o.kind === "hero" ? duo(o.ids[0], o.skin, { pos: `${20 + r() * 60}% 35%` })
      : course(o.seed, o.skin, { dense: 0.6, flag: false, line: false }) + duo(o.ids[0], o.skin, { side: true, pos: "65% 30%" })) + halftone(o.skin, Math.round(r() * 60 - 30)) +
      (o.label ? `<b class="ghost" style="-webkit-text-stroke:1.5px ${o.skin.hi}">${o.label}</b>` : "") + grain,
    // a strip of real episodes, each recoloured, angled across the course
    mosaic: (o, r) => course(o.seed, o.skin, { dense: 0.6, op: 0.9 }) + `<div class="strip" style="transform:rotate(${-6 - r() * 6}deg)">${o.ids.slice(0, 5).map((id, i) =>
      `<div class="${i === 2 ? "lit" : ""}">${i === 2 ? `<img loading="lazy" alt="" ${OE} src="${yt(id)}">` : duo(id, o.skin, { glow: false })}</div>`).join("")}</div>
      <i class="wash2" style="background:linear-gradient(180deg,transparent 30%,${o.skin.s1}ee)"></i>` + grain,
    // two players, each in their own colour, split on the diagonal
    faceoff: (o, r) => {
      const [p, q] = o.faces, cut = 45 + r() * 10;
      if (o.kind !== "hero") {
        const coin = (f, cls) => `<div class="coin ${cls}" style="--ring:${f.skin.ac};background:${f.skin.s1}">${f.img ? `<img loading="lazy" alt="" ${OE} src="${f.img}">` : `<b style="color:${f.skin.hi}">${f.ini}</b>`}</div>`;
        return `<div class="half" style="background:${p.skin.s1}">${lines(o.seed + "a", p.skin, 0.55)}</div><div class="half r" style="background:${q.skin.s1};clip-path:polygon(58% 0,100% 0,100% 100%,44% 100%)">${lines(o.seed + "b", q.skin, 0.55)}</div>
          ${coin(p, "c1")}${coin(q, "c2")}<b class="vs sm" style="background:${o.skin.ac};color:${o.skin.s1}">VS</b>` + grain;
      }
      const face = (f) => f.img ? duo(null, f.skin, { src: f.img, pos: "center 30%" }) : `<div class="duo" style="background:${f.skin.s1}">${course(o.seed + f.ini, f.skin, { flag: false, line: false })}<b class="ini" style="color:${f.skin.hi}">${f.ini}</b></div>`;
      return `<div class="fo" style="right:auto;width:${cut + 8}%;clip-path:polygon(0 0,100% 0,${((cut - 8) / (cut + 8) * 100).toFixed(1)}% 100%,0 100%)">${face(p)}</div>
        <div class="fo r" style="left:${cut - 8}%;clip-path:polygon(${(16 / (108 - cut) * 100).toFixed(1)}% 0,100% 0,100% 100%,0 100%)">${face(q)}</div>
        ${lines(o.seed, o.skin, 0.25)}<b class="vs" style="left:${cut}%;top:34%;background:${o.skin.ac};color:${o.skin.s1}">VS</b>` + grain;
    },
    // one player: their picture recoloured, contour rings spreading out from it
    portrait: (o, r) => {
      const f = o.faces[0];
      return course(o.seed, f.skin, { dense: 1.2, flag: false, line: r() < 0.5 }) +
        `<div class="pt" style="box-shadow:0 0 0 3px ${f.skin.hi}55,0 0 0 10px ${f.skin.ac}33">${f.img ? duo(null, f.skin, { src: f.img, glow: false }) : `<b class="ini" style="color:${f.skin.hi}">${f.ini}</b>`}</div>` + grain;
    },
  };

  function pick(o) {
    const r = rnd(o.seed);
    if (o.faces?.length >= 2 && (o.kind === "story" || o.kind === "hero") && (o.faces.some((f) => f.img) || r() < 0.6)) return ["faceoff", r];
    if (o.faces?.length === 1 && o.kind === "person") return ["portrait", r];
    if (!o.ids?.length) return o.faces?.length >= 2 ? ["faceoff", r] : ["topo", r];
    const opts = o.kind === "hero" ? [["duo", 4], ["split", 3], ["halftone", 2], ["topo", 1]]
      : o.kind === "collection" ? [["topo", 1]]
      : [["topo", 4], ["duo", 3], ["split", 3], ["halftone", 2], ["mosaic", o.ids.length >= 4 ? 1 : 0]];
    const tot = opts.reduce((a, [, w]) => a + w, 0);
    let x = r() * tot;
    for (const [n, w] of opts) if ((x -= w) < 0) return [n, r];
    return ["topo", r];
  }

  window.art = function (o) {
    o = { ids: [], faces: [], ...o, seed: o.seed ?? o.label ?? "gw" };
    const [name, r] = pick(o);
    return `<div class="art a-${name}" aria-hidden="true">${LAYOUTS[name](o, r)}</div>`;
  };
  window.artFace = (p, size = 56) => p.img
    ? `<span class="av img" style="--pc:${p.skin.ac};--s:${size}px;background-image:url('${p.img}')"><span class="sr">${p.ini}</span></span>` : null;
})();
