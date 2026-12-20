// Golf Watch offline copy: the app shell and the last library pages you opened stay on the device,
// so browsing works with no signal. Everything is fetched fresh when there is a connection.
const C = "gw-v4";
const SHELL = ["./", "style.css", "art.js", "app.js", "app2.js", "pages.js", "static.js", "manifest.webmanifest", "icon.svg", "icon-192.png"];
self.addEventListener("install", (e) => { self.skipWaiting(); e.waitUntil(caches.open(C).then((c) => c.addAll(SHELL)).catch(() => {})); });
self.addEventListener("activate", (e) => e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== C).map((k) => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (url.origin !== location.origin || e.request.method !== "GET" || url.pathname.includes("/api/auth/") || url.pathname.startsWith("/media/")) return;
  e.respondWith(fetch(e.request).then((r) => {
    if (r.ok) { const copy = r.clone(); caches.open(C).then((c) => c.put(e.request, copy)); }
    return r;
  }).catch(() => caches.match(e.request).then((m) => m || (url.pathname.startsWith("/api/") ? new Response('{"detail":"offline"}', { status: 503, headers: { "content-type": "application/json" } }) : caches.match("./")))));
});
