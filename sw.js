// Keeps MonFont on the visitor's device, so the next visit opens at once, also without a connection.
// To switch it off for everyone: replace this file with one that only calls self.registration.unregister().
//
//   the app (/)          shown from the copy, while the server is asked for a newer one. A new version is stored as a whole
//                        (the files in WITH first, the page last), so what is shown always belongs together. Nobody stays
//                        behind: a page nobody has touched yet is told to reload, any other shows it on the next visit.
//   files with a version in their name (preview packs, previews with ?v=, css with ?v=)   kept, never asked about again
//   other pages, previews and data   shown from the copy and refreshed behind it
//   a page that was never opened, without a connection   offline() below, in the language of the address
// A failure to store something (a full disk, a private window) must never cost the visitor the file itself.
const APP = "monfont-app-2", FILES = "monfont-files-2", PAGES = "monfont-pages-2";
const WITH = ["/assets/get.js", "/mogul.json", "/data/collections.json"];
const VERSIONED = /^\/(previews\/(p\/\w+\.bin$|.+\.woff2\?v=)|assets\/.+\?v=)/;
const REFRESHED = /^\/(previews\/.+\.woff2|data\/[^/]+\.json)$/;
const STATIC = /^\/(en\/)?(font|collection|guide|mogul)\//;
const MAX_PAGES = 80;

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil((async () => {
  for (const k of await caches.keys()) if (![APP, FILES, PAGES].includes(k)) await caches.delete(k);
  await self.clients.claim();
})().then(() => { update(); })));   // take a copy of the page for the next visit. Not waited for: until this is over, every request waits

const match = async (name, url) => { try { return await (await caches.open(name)).match(url); } catch { /* no storage */ } };
const keep = async (name, url, res) => { try { await (await caches.open(name)).put(url, res); return true; } catch { return false; } };

let updating = null;
function update() {
  return updating || (updating = (async () => {
    const ask = { cache: "no-cache", signal: AbortSignal.timeout(20000) };   // an unchanged file costs one short answer
    const res = await fetch("/", ask);
    if (res.status !== 200 || res.redirected) return;
    const html = await res.clone().text(), old = await match(APP, "/"), same = !!old && await old.text() === html;
    if (!html.trimEnd().endsWith("</html>")) return;       // cut off on the way
    const rest = await Promise.all(WITH.map(u => fetch(u, ask)));
    for (const [i, r] of rest.entries()) if (r.status === 200) await keep(APP, WITH[i], r);
    if (same || !await keep(APP, "/", res) || !old) return;
    for (const c of await self.clients.matchAll({ type: "window" })) c.postMessage("new-version");
  })().catch(() => {}).finally(() => { updating = null; }));
}

// The page has all preview packs: store them, and drop those of older versions
async function keepPacks() {
  let page = await match(APP, "/");
  if (!page) { await update(); page = await match(APP, "/"); }
  if (!page) return;
  const cache = await caches.open(FILES), want = new Set([...(await page.text()).matchAll(/^ {2}\["([0-9a-f]{10})", "/gm)].map(m => `/previews/p/${m[1]}.bin`));
  if (!want.size) return;
  for (const k of await cache.keys()) { const p = new URL(k.url).pathname; if (p.startsWith("/previews/p/") && !want.delete(p)) await cache.delete(k); }
  for (const u of want) { const r = await fetch(u, { cache: "force-cache" }); if (r.status === 200) await cache.put(u, r); }
}
self.addEventListener("message", e => { if (e.data === "keep-packs") e.waitUntil(keepPacks().catch(() => {})); });

async function versioned(e, url) {
  const old = await match(FILES, url);
  if (old) return old;
  const r = await fetch(url, { cache: "force-cache" });
  if (r.status === 200) {
    const copy = r.clone();
    e.waitUntil((async () => {
      const cache = await caches.open(FILES);
      if (url.includes("?")) await cache.delete(url, { ignoreSearch: true });   // the version before this one
      await cache.put(url, copy);
    })().catch(() => {}));
  }
  return r;
}
async function refreshed(e, name) {
  const old = await match(name, e.request);
  const fresh = fetch(e.request).then(r => {
    if (r.status === 200 && !r.redirected) { const copy = r.clone(); e.waitUntil(keep(name, e.request, copy).then(() => name === PAGES && trim())); }
    return r;
  });
  if (!old) return fresh;
  e.waitUntil(fresh.catch(() => {}));
  return old;
}
async function trim() {
  const cache = await caches.open(PAGES), all = await cache.keys();
  for (const k of all.slice(0, Math.max(0, all.length - MAX_PAGES))) await cache.delete(k);
}

function offline(url) {
  const en = /^\/en\/|[?&]lang=en\b/.test(url.pathname + url.search);
  const [title, text, home, again] = en
    ? ["No connection", "You haven’t opened this page before, so there is no copy of it on this device. It will open by itself once you are back online.", "Open the font library", "Try again"]
    : ["Интернэт алга", "Энэ хуудсыг өмнө нь нээж байгаагүй тул төхөөрөмж дээр хуулбар нь алга. Интернэт ормогц өөрөө нээгдэнэ.", "Фонтын сан нээх", "Дахин оролдох"];
  return new Response(`<!doctype html><html lang="${en ? "en" : "mn"}"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex"><title>${title} | MonFont</title>
<style>:root{color-scheme:light dark;--bg:#f4f3ef;--ink:#141416;--ink-2:#4d4d55;--line:#d2cfc6}@media(prefers-color-scheme:dark){:root{--bg:#111113;--ink:#f1f0ec;--ink-2:#b4b3ad;--line:#3b3b41}}
body{margin:0;min-height:100vh;display:grid;place-content:center;padding:24px;box-sizing:border-box;background:var(--bg);color:var(--ink);font:16px/1.55 Inter,system-ui,sans-serif}main{max-width:440px}h1{margin:0 0 10px;font-size:32px;line-height:1.1}p{margin:0 0 22px;color:var(--ink-2)}
a{display:inline-block;margin:0 8px 8px 0;padding:10px 18px;border:1px solid var(--line);border-radius:999px;color:inherit;font-weight:600;text-decoration:none}a:first-of-type{background:var(--ink);border-color:var(--ink);color:var(--bg)}</style>
<main><h1>${title}</h1><p>${text}</p><a href="${en ? "/?lang=en" : "/"}">${home}</a><a href="" onclick="location.reload();return false">${again}</a></main>
<script>addEventListener("online",()=>location.reload())</script></html>`, { status: 503, headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" } });
}

self.addEventListener("fetch", e => {
  const q = e.request, u = new URL(q.url), path = u.pathname;
  if (q.method !== "GET" || u.origin !== location.origin || q.headers.has("range")) return;
  if (q.mode === "navigate") {
    if (path === "/" || path === "/index.html") {
      e.respondWith(match(APP, "/").then(old => old || fetch(q)).catch(() => offline(u)));
      e.waitUntil(update());
    } else if (STATIC.test(path)) e.respondWith(refreshed(e, PAGES).catch(() => offline(u)));
  } else if (VERSIONED.test(path + u.search)) e.respondWith(versioned(e, path + u.search));
  else if (WITH.includes(path)) e.respondWith(match(APP, path).then(old => old || fetch(q)));   // refreshed together with the app
  else if (REFRESHED.test(path)) e.respondWith(refreshed(e, FILES));
});
