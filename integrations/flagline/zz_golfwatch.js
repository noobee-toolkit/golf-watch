/* Golf Watch inside Flagline. Copy this file to flagline/site/js/ and add ONE line after Flagline's other scripts:
     <script src="js/zz_golfwatch.js"></script>
   It adds a "Watch" page under Swing, and GolfWatch.openLessons(fault) for the swing analyser.
   Nothing in Flagline's own files changes. Set the server once in the browser console if it isn't on this machine:
     localStorage.setItem('gw.server','https://<your-tailscale-name>.ts.net')
   (Flagline on HTTPS needs Golf Watch on HTTPS too: use `tailscale serve 8765` on the machine running it.) */
(() => {
  if (typeof TABS === 'undefined' || typeof show !== 'function') return; // not inside Flagline
  const server = () => (localStorage.getItem('gw.server') || 'http://localhost:8765').replace(/\/$/, '');
  if (!TABS.includes('watch')) TABS.push('watch');
  const anchor = document.getElementById('v-home') || document.querySelector('section.view');
  const sec = document.createElement('section');
  sec.className = 'view'; sec.id = 'v-watch'; sec.hidden = true;
  sec.innerHTML = '<iframe id="gwFrame" title="Golf Watch" allow="autoplay; fullscreen; picture-in-picture" ' +
    'style="width:100%;height:calc(100vh - 160px);border:0;border-radius:12px;background:#0F1411"></iframe>';
  anchor.parentElement.appendChild(sec);
  if (typeof SECTIONS !== 'undefined') {
    const swing = SECTIONS.find((s) => s.id === 'swing') || SECTIONS[0];
    if (!swing.items.some((i) => i[0] === 'watch')) swing.items.push(['watch', 'Watch']);
  }
  let wantedHash = '#/';
  const mount = () => {
    const f = document.getElementById('gwFrame');
    const src = server() + '/?embed=1' + wantedHash;
    if (f.src !== src) f.src = src;
  };
  const _show = show;
  show = function (t) { const r = _show.apply(this, arguments); if (curTab === 'watch') mount(); return r; }; // eslint-disable-line no-global-assign
  window.GolfWatch = {
    server,
    /** Open lessons for a fault: a key ('slice', 'hook', 'fat', 'thin', 'shank', 'sway', 'early_extension',
        'over_the_top', 'flip', ...) or Flagline's own fault sentence, which Golf Watch maps for you. */
    openLessons(fault) {
      const key = String(fault || '').trim();
      wantedHash = /^[a-z_]+$/.test(key) ? `#/lessons/fault:${key}` : `#/lessons-text/${encodeURIComponent(key)}`;
      navGo('watch');
    },
    open(hash = '#/') { wantedHash = hash; navGo('watch'); },
    async lessons(fault) { const r = await fetch(`${server()}/api/lessons?fault=${encodeURIComponent(fault)}`); return r.json(); },
  };
})();
