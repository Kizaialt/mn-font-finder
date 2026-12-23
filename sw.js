// Keeps MonFont's own font previews and data on the visitor's device, so the next visit shows them at once.
// Answers from the cache first and refreshes the copy in the background. Pages themselves always come from the
// network. To switch it off for everyone: replace this file with one that only calls self.registration.unregister().
const CACHE = "monfont-1";
const OURS = /^\/(previews\/.+\.woff2|data\/[^/]+\.json|assets\/.+\.css\?v=\w+)$/;

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil((async () => {
  for (const k of await caches.keys()) if (k !== CACHE) await caches.delete(k);
  await self.clients.claim();
})()));

self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin || !OURS.test(u.pathname + u.search) || e.request.headers.has("range")) return;
  e.respondWith((async () => {
    const cache = await caches.open(CACHE), old = await cache.match(e.request);
    const fresh = fetch(e.request).then(async r => { if (r.status === 200) await cache.put(e.request, r.clone()); return r; });
    if (!old) return fresh;
    e.waitUntil(fresh.catch(() => {}));
    return old;
  })());
});
