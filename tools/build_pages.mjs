// Build MonFont's static, indexable pages (built-in modules only):
//   node tools/build_pages.mjs [--date YYYY-MM-DD] [--collections FILE] [--pairings FILE] [--guides DIR]
// Reads data/library.json (tools/export_lib.mjs), mogul.json, and when present data/collections.json and
// content/guides/*.json. Deletes and rewrites only what it owns: font/, mogul/, collection/, guide/,
// sitemap.xml, robots.txt, 404.html. The only date is --date (default today), for pages that are new or changed since the last build.
import fs from "node:fs";
import crypto from "node:crypto";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const SITE = "https://monfont.space";
const args = process.argv.slice(2);
const arg = (name, def) => { const i = args.indexOf("--" + name); return i >= 0 ? args[i + 1] : def; };
const today = new Date();
const DATE = arg("date", `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`);
if (!/^\d{4}-\d{2}-\d{2}$/.test(DATE)) throw new Error("--date must be YYYY-MM-DD");
const COLLECTIONS = path.resolve(ROOT, arg("collections", "data/collections.json"));
const GUIDES = path.resolve(ROOT, arg("guides", "content/guides"));

const LIBRARY = JSON.parse(fs.readFileSync(path.join(ROOT, "data", "library.json"), "utf8"));
const MOGUL = JSON.parse(fs.readFileSync(path.join(ROOT, "mogul.json"), "utf8"));
const S = LIBRARY.strings, K = LIBRARY.constants, PRESETS = K.PRESETS;
const readJson = (file, what) => {
  if (!fs.existsSync(file)) { console.log(`note: ${what} not found (${path.relative(ROOT, file)}), skipping those pages`); return null; }
  return JSON.parse(fs.readFileSync(file, "utf8"));
};

// ---------- helpers ----------
const slugOf = s => String(s).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
const esc = s => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const cssName = s => "'" + String(s).replace(/[\\'"<>]/g, "") + "'";
const mnText = v => v == null ? "" : typeof v === "string" ? v : (v.mn ?? "");
const byName = (a, b) => a.localeCompare(b, "en", { sensitivity: "base" });
const ext = (href, text, cls = "") => `<a${cls ? ` class="${cls}"` : ""} href="${esc(href)}" target="_blank" rel="noopener">${esc(text)}</a>`;
const uniqChars = s => [...new Set([...s])].join("");
const LOGO = '<svg viewBox="0 0 35 35" aria-hidden="true"><path fill="#fff6e6" d="M1 1H34V34H1Z"/><path fill="#c4261d" fill-rule="evenodd" d="M35 0H0V35H35ZM33 17V33H2V17ZM25 3V8H24V4H23V9H30V4H29V8H28V3H31V16H28V11H29V15H30V10H23V15H24V11H25V16H22V3ZM14 3H21V16H14ZM13 16H12V4H9V13H10V7H11V14H6V7H7V13H8V4H5V16H4V3H13ZM26 23H27V19H28V31H29V19H30V23H31V18H26ZM21 25H24V31H25V18H24V24H21V18H20V31H21ZM20 4H15V15H20ZM16 5H19V14H16ZM14 31H19V18H14ZM15 30V19H18V30ZM18 6H17V13H18ZM17 20H16V29H17ZM8 20H4V29H8V31H9V29H13V20H9V18H8ZM9 28V21H12V28ZM8 28H5V21H8ZM10 27H11V22H10ZM7 22H6V27H7Z"/></svg>';
const FAVICON = (() => { const m = /<link rel="icon" href="([^"]+)">/.exec(fs.readFileSync(path.join(ROOT, "index.html"), "utf8")); if (!m) throw new Error("favicon not found in index.html"); return m[1]; })();
const NAV = [["/font/", "Фонтууд"], ["/collection/", "Цуглуулга"], ["/guide/", "Заавар"], ["/mogul/", "Mogul фонтууд"]];
const SENTENCE = PRESETS.sentence;

// What the download button gets (tools/make_downloads.py); null when only the source page is known
function downloads(slug) {
  const d = JSON.parse(fs.readFileSync(path.join(ROOT, "data/get", slug + ".json"), "utf8"));
  return d.f || d.z ? d : null;
}
// The rules for the single-file list live in assets/get.js; the pages use the same ones
const { styleOf, singles } = vm.runInNewContext("window.MonGet", (() => {
  const c = { window: {}, document: { addEventListener() {}, documentElement: {} }, matchMedia: () => ({ matches: false }), Uint32Array, Map };
  vm.runInNewContext(fs.readFileSync(path.join(ROOT, "assets/get.js"), "utf8"), c);
  return c;
})());

// Inline script: the text box updates the previews; previews of fonts that only work when installed
// (Windows, Mogul, local-only) are dimmed when this computer doesn't have the font.
// data-f: the fonts for typed text (the card itself starts with the tiny file); fetched as soon as someone reaches for the box.
const SCRIPT = `<script>(()=>{const i=document.getElementById("try"),b=[...document.querySelectorAll("[data-pv]")];if(i){const w=()=>{for(const l of document.querySelectorAll("link[data-late]"))l.rel="stylesheet";for(const e of b)if(e.dataset.f)document.fonts.load("20px "+e.dataset.f.split(",")[0])};for(const n of["pointerenter","pointerdown","focus"])i.addEventListener(n,w,{once:true});i.addEventListener("input",()=>{const own=i.value.trim();for(const e of b){if(own&&e.dataset.f){e.style.fontFamily=e.dataset.f;delete e.dataset.f}e.textContent=own?i.value:e.dataset.pv}})}const c=document.createElement("canvas").getContext("2d"),w=f=>{c.font="40px "+f;return c.measureText("\\u04e8\\u043d\\u0434\\u04e9\\u0440 \\u04ae\\u04af\\u043b\\u0441 Mmwil 0123").width};for(const p of document.querySelectorAll("[data-local]")){const f='"'+p.dataset.local+'"';if(!["monospace","serif","sans-serif"].some(g=>w(f+", "+g)!==w(g)))p.classList.add("missing")}})();</script>`;

const CSS_V = crypto.createHash("sha256").update(fs.readFileSync(path.join(ROOT, "assets/pages.css"), "utf8").replace(/\r/g, "")).digest("hex").slice(0, 8);
const SW = `<script>if("serviceWorker"in navigator&&location.hostname==="monfont.space")addEventListener("load",()=>navigator.serviceWorker.register("/sw.js").catch(()=>{}))</script>\n`;

function page({ url, title, desc, crumbs, head = "", body, section, noindex = false, script = false }) {
  const canonical = SITE + url;
  const ld = crumbs && crumbs.length ? JSON.stringify({
    "@context": "https://schema.org", "@type": "BreadcrumbList",
    itemListElement: crumbs.map(([name, href], i) => ({ "@type": "ListItem", position: i + 1, name, item: SITE + (href || url) })),
  }).replace(/</g, "\\u003c") : "";
  return `<!doctype html>
<html lang="mn">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(title)}</title>
<meta name="description" content="${esc(desc)}">
${noindex ? '<meta name="robots" content="noindex">\n' : ""}<link rel="canonical" href="${esc(canonical)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="MonFont">
<meta property="og:title" content="${esc(title)}">
<meta property="og:description" content="${esc(desc)}">
<meta property="og:url" content="${esc(canonical)}">
<meta property="og:image" content="${SITE}/og.png?v=3">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#141416">
<link rel="icon" href="${FAVICON}">
<link rel="stylesheet" href="/assets/pages.css?v=${CSS_V}">
<script type="speculationrules">{"prerender":[{"where":{"href_matches":["/font/*","/collection/*","/guide/*","/mogul/*"]},"eagerness":"moderate"}]}</script>
${head}${ld ? `<script type="application/ld+json">${ld}</script>\n` : ""}</head>
<body>
<header class="site"><div class="wrap"><a class="mark" href="/" aria-label="MonFont: нүүр хуудас">${LOGO}<span class="wm">MonFont</span></a>
<nav aria-label="Хэсгүүд">${NAV.map(([h, t]) => `<a href="${h}"${section === h ? ' aria-current="true"' : ""}>${t}</a>`).join("")}</nav></div></header>
<main class="wrap">
${crumbs && crumbs.length ? `<nav class="crumbs" aria-label="Байршил"><ol>${crumbs.map(([name, href], i) => i === crumbs.length - 1 ? `<li aria-current="page">${esc(name)}</li>` : `<li><a href="${href}">${esc(name)}</a></li>`).join("")}</ol></nav>\n` : ""}${body}
</main>
<footer><div class="wrap">
<nav aria-label="Холбоосууд"><a href="/">MonFont</a><a href="/font/">Бүх фонт</a><a href="/collection/">Цуглуулга</a><a href="/guide/">Заавар</a><a href="/mogul/">Mogul фонтууд</a></nav>
<p>Ө ө Ү ү үсэг бүрэн фонтыг олж, зар сурталчилгаанд ашиглаж болох эсэхийг харуулна. Лицензийн мэдээлэл нь лавлагаа бөгөөд хуулийн зөвлөгөө биш.</p>
</div></footer>
${script ? SCRIPT + "\n" : ""}${section === "/font/" && script ? `<script src="/assets/get.js" defer></script>\n` : ""}${SW}</body>
</html>
`;
}

// ---------- output ----------
const OWNED_DIRS = ["font", "mogul", "collection", "guide"];
// A page keeps its date in the sitemap until its content changes. What counts is the page as it lies here from the last build,
// without the versions of the files it loads (?v=) and its tab icon: those change every page and nothing a reader sees.
const SITEMAP = path.join(ROOT, "sitemap.xml"), lastMap = fs.existsSync(SITEMAP) ? fs.readFileSync(SITEMAP, "utf8") : "";
const lastDates = new Map([...lastMap.matchAll(/<loc>([^<]+)<\/loc><lastmod>([^<]+)</g)].map(m => [m[1], m[2]]));
const content = html => crypto.createHash("sha256").update(html.replace(/\r/g, "").replace(/<link rel="icon"[^>]*>/g, "").replace(/\?v=[\w-]+/g, "")).digest("hex").slice(0, 12);
const before = new Map();      // address -> the content of the last build
for (const d of OWNED_DIRS) if (fs.existsSync(path.join(ROOT, d))) for (const f of fs.readdirSync(path.join(ROOT, d), { recursive: true }))
  if (path.basename(f) === "index.html") before.set("/" + path.join(d, path.dirname(f), "/").split(path.sep).join("/"), content(fs.readFileSync(path.join(ROOT, d, f), "utf8")));
for (const d of OWNED_DIRS) fs.rmSync(path.join(ROOT, d), { recursive: true, force: true });
const written = { font: 0, mogul: 0, collection: 0, guide: 0, other: 0 };
let bytes = 0;
const HOME = content(fs.readFileSync(path.join(ROOT, "index.html"), "utf8"));      // the app itself is not built here: the sitemap notes which version its date belongs to
const sitemap = [{ loc: SITE + "/", lastmod: lastMap.includes(`<!-- index.html ${HOME} -->`) && lastDates.get(SITE + "/") || DATE }];
function write(url, html, { sitemap: inMap = true, lastmod } = {}) {
  const rel = url.endsWith("/") ? url + "index.html" : url;
  const file = path.join(ROOT, ...rel.split("/").filter(Boolean));
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, html);
  bytes += Buffer.byteLength(html);
  const top = rel.split("/")[1];
  written[top in written ? top : "other"]++;
  if (inMap) sitemap.push({ loc: SITE + url, lastmod: lastmod || before.get(url) === content(html) && lastDates.get(SITE + url) || DATE });
}

// ---------- library ----------
// One page per family. Cascadia Code/Mono are both a Google font and a Windows font: one page, the free record.
const pages = new Map();   // slug -> { e, alsoWindows }
for (const e of LIBRARY.fonts) {
  const p = pages.get(e.slug);
  if (!p) pages.set(e.slug, { e, alsoWindows: false });
  else if (p.e.family !== e.family) throw new Error(`slug clash: ${p.e.family} / ${e.family}`);
  else if (e.kind === "windows") p.alsoWindows = true;
}
const LIB = [...pages.values()].map(p => Object.assign(p.e, { alsoWindows: p.alsoWindows }));
const LIB_BY_NAME = new Map(LIB.map(e => [e.family.toLowerCase(), e]));
const fontUrl = e => `/font/${e.slug}/`;
const CAT_ORDER = ["S", "R", "D", "H", "M"];
const catWord = c => (S.cat[c] && S.cat[c].mn) || c;

// Mogul rows: [name, real, designer, maker, lic c/w/u/fc/fp/o, url, original has Ө/Ү y/n/u, look-alike, confidence h/m/l, short real, short maker]
const MOGUL_ROWS = MOGUL.rows.filter(r => r[1]);
const mogulSlugs = new Map();
for (const r of MOGUL_ROWS) {
  const s = slugOf(r[0]);
  if (!s) throw new Error("empty mogul slug: " + r[0]);
  if (mogulSlugs.has(s)) throw new Error(`mogul slug clash: ${r[0]} / ${mogulSlugs.get(s)[0]}`);
  mogulSlugs.set(s, r);
}
const mogulUrl = r => `/mogul/${slugOf(r[0])}/`;
const mogulAlts = new Map();   // library family (lower) -> mogul rows it replaces
for (const r of MOGUL_ROWS) if (r[7]) { const k = r[7].toLowerCase(); if (!mogulAlts.has(k)) mogulAlts.set(k, []); mogulAlts.get(k).push(r); }

// ---------- font loading ----------
const gfName = e => e.q.split(":")[0];
const gfWeights = e => {
  const up = [...new Set(e.styles.filter(s => !s.endsWith("i")).map(Number))].sort((a, b) => a - b);
  if (!up.length) return { regular: 400, bold: null };
  const regular = up.includes(400) ? 400 : up.reduce((a, b) => Math.abs(b - 400) < Math.abs(a - 400) ? b : a);
  return { regular, bold: up.includes(700) && regular !== 700 ? 700 : null };
};
const gfFamilyParam = (e, bold) => {
  const w = gfWeights(e);
  const ws = [w.regular, bold ? w.bold : null].filter(Boolean);
  return ws.length === 1 && ws[0] === 400 ? gfName(e) : `${gfName(e)}:wght@${ws.join(";")}`;
};
const gfHref = list => `https://fonts.googleapis.com/css2?${list.map(p => "family=" + p).join("&amp;")}&amp;display=swap`;
const gfLink = list => `<link rel="stylesheet" href="${gfHref(list)}" media="print" onload="this.media='all'"><noscript><link rel="stylesheet" href="${gfHref(list)}"></noscript>\n`;
const GF_CONNECT = `<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n`;
// previews/s/ (tools/make_small_previews.py): ~2 KB per font with only the letters of SENTENCE
const smallUrl = e => e.preview === "gf" ? `/previews/s/g/${e.slug}.woff2` : e.pv ? `/${e.pv.replace("previews/", "previews/s/")}` : null;
const smallAlias = e => "s-" + e.slug;
function smallFace(e) {
  const u = smallUrl(e);
  if (!fs.existsSync(path.join(ROOT, u))) throw new Error(`no ${u}: run tools/make_small_previews.py`);
  return `@font-face{font-family:${cssName(smallAlias(e))};src:url(${u}) format("woff2");font-display:block}`;
}
const smallHead = list => { const l = list.filter(smallUrl); return l.length ? `<style>${l.map(smallFace).join("")}</style>\n` : ""; };
// The file with every everyday letter (data/previews.json, same tool): what a font's own page shows, and what typed text needs.
// "block": the text stays away for the moment the file needs, instead of showing in another font first.
const MID = readJson(path.join(ROOT, "data/previews.json"), "previews").fonts;
{
  const packed = new Set([...fs.readFileSync(path.join(ROOT, "index.html"), "utf8").matchAll(/^ {2}\["[0-9a-f]{10}", "([^"]+)"\],/gm)].flatMap(m => m[1].split(" ").map(x => x.split(/[.!]/)[0])));
  const out = LIB.filter(e => smallUrl(e) && !packed.has(e.slug));
  if (out.length) throw new Error(`not in the packs of index.html: ${out.map(e => e.family).join(", ")}: run tools/make_small_previews.py`);
}
const mid = e => { const m = MID[e.slug]; if (!m || !fs.existsSync(path.join(ROOT, m.file))) throw new Error(`no preview for ${e.family}: run tools/make_small_previews.py`); return m; };
const midUrl = e => `/${mid(e).file}?v=${mid(e).v}`;
const midAlias = e => "m-" + e.slug;
const midFace = e => `@font-face{font-family:${cssName(midAlias(e))};src:url(${midUrl(e)}) format("woff2");font-display:block}`;
const needsFull = e => e.preview !== "gf" && e.pv && mid(e).file !== e.pv;   // for rare letters
const pvAlias = e => "pv-" + e.slug;
const faceCss = e => `@font-face{font-family:${cssName(pvAlias(e))};src:url(/${e.pv}) format("woff2");font-display:swap}`;
// How one font is shown: { css: font-family value, small: the same with only the tiny file, local: true if it only works when installed }
function fontStack(e) {
  if (!smallUrl(e)) return { css: `${cssName(e.family)}, sans-serif`, local: true };
  const rare = e.preview === "gf" ? cssName(e.family) + ", " : needsFull(e) ? cssName(pvAlias(e)) + ", " : "";
  return { css: `${cssName(midAlias(e))}, ${rare}sans-serif`, bold: `${rare}${cssName(midAlias(e))}, sans-serif`, small: `${cssName(smallAlias(e))}, sans-serif`, local: false };
}
// <head> of a font's own page: our file first and at once; Google's own styles behind it, for the bold line and rare letters.
function fontHead(e) {
  if (!smallUrl(e)) return "";
  return `<link rel="preload" href="${midUrl(e)}" as="font" type="font/woff2" crossorigin>\n<style>${midFace(e)}${needsFull(e) ? faceCss(e) : ""}</style>\n`
    + (e.preview === "gf" ? GF_CONNECT + gfLink([gfFamilyParam(e, true)]) : "");
}
// <head> of a collection: the tiny files (previews/s/ has the letters of its sample text); the rest only for typed text (SCRIPT).
function fontsHead(list) {
  const l = list.filter(smallUrl), gf = l.filter(e => e.preview === "gf");
  let out = l.length ? `<style>${l.map(e => smallFace(e) + midFace(e) + (needsFull(e) ? faceCss(e) : "")).join("")}</style>\n` : "";
  for (let i = 0; i < gf.length; i += 8) out += `<link data-late href="${gfHref(gf.slice(i, i + 8).map(e => gfFamilyParam(e, false)))}">\n`;
  return out;
}

// ---------- shared bits ----------
const localNote = e => e.kind === "windows" ? "Windows дээр суусан бол харагдана." : "Таны компьютерт суусан бол харагдана.";
function previewBlock(e, stack, { bold, localName } = {}) {
  const st = `style="font-family:${esc(stack.css)}"`;
  return `<section class="preview"${stack.local ? ` data-local="${esc(localName || e.family)}"` : ""} aria-label="Жишээ">
<input id="try" type="text" placeholder="Өөрийн текстээ бичээд үзээрэй" aria-label="Жишээ текст" autocomplete="off">
<p class="big" ${st} data-pv="${esc(SENTENCE)}">${esc(SENTENCE)}</p>
${bold ? `<p class="bold" style="font-family:${esc(stack.bold)}" data-pv="${esc(SENTENCE)}">${esc(SENTENCE)}</p>\n` : ""}<p class="full" ${st}>${esc(PRESETS.full)}</p>
${stack.local ? `<p class="note">${esc(localName ? "Таны компьютерт суусан бол харагдана." : localNote(e))}</p>\n` : ""}</section>`;
}
// live: the page's text box may change the sample (only where the full font is loaded, not just the tiny file)
const fontCard = (e, sampleText, extra = "", live = false) => {
  const stack = fontStack(e);
  const sample = stack.local ? "" : `<span class="s" style="font-family:${esc(stack.small)}"${live ? ` data-pv="${esc(sampleText)}" data-f="${esc(stack.css)}"` : ""}>${esc(sampleText)}</span>`;
  return `<li><a href="${fontUrl(e)}"><span class="n">${esc(e.family)}</span>${sample}${extra || (stack.local ? `<span class="d">${esc(e.kind === "windows" ? "Windows-тэй ирдэг" : catWord(e.cat))}</span>` : "")}</a></li>`;
};
const kindOrder = { free: 0, mn: 1, windows: 2 };

// ---------- font pages ----------
// The six that look most like it, closest first (tools/make_similar.py). A font that is not in the list yet gets others of its category.
const SIMILAR = readJson(path.join(ROOT, "data/similar.json"), "similar fonts") || {}, unlisted = [];
function similarFonts(e) {
  const near = (SIMILAR[e.slug] || []).map(s => pages.get(s)?.e).filter(Boolean);
  if (near.length >= 6) return near.slice(0, 6);
  unlisted.push(e.family);
  const same = LIB.filter(x => x.cat === e.cat && x !== e && !near.includes(x) && x.lic !== S.personal).sort((a, b) => byName(a.family, b.family)), i = same.findIndex(x => byName(x.family, e.family) > 0);
  const next = i < 0 ? same : [...same.slice(i), ...same.slice(0, i)];
  return [...near, ...next.filter(smallUrl), ...next.filter(x => !smallUrl(x))].slice(0, 6);   // a preview we can show beats a local-only one
}

// an address written so that simple address collectors do not find it
const mail = a => { const m = [...a].map(c => `&#${c.charCodeAt(0)};`).join(""); return `<a href="&#109;ailto:${m}">${m}</a>`; };

function fontPage(e) {
  const tugTxt = e.tug ? ", ₮ тэмдэгтэй" : "";
  let title, desc;
  if (e.kind === "mn") {
    title = `${e.family} — Ө ө Ү ү ₮ нэмсэн үнэгүй фонт | MonFont`;
    desc = `${e.family} бол ${e.basedOn} фонтод Ө ө Ү ү ₮ нэмсэн MN хувилбар бөгөөд нээлттэй лицензтэй (${e.lic}) тул зар сурталчилгаа, лого, хэвлэл, видео, вэбэд үнэгүй ашиглаж болно.`;
  } else if (e.kind === "windows") {
    title = `${e.family} — Windows-тэй ирдэг, Ө, Ү үсэгтэй фонт | MonFont`;
    desc = `${e.family} фонт Windows-тэй ирдэг, Ө ө Ү ү үсэгтэй${tugTxt}; зар сурталчилгаа, лого, хэвлэл, видеонд ашиглаж болох ч вэб сайтад байршуулах, бусдад өгөхийг хориглоно.`;
  } else if (e.note && e.lic === S.personal) {
    title = `${e.family} фонт татах — Ө, Ү үсэгтэй, гар бичмэл | MonFont`;
    desc = `${e.family}: яруу найрагч Бэгзийн Явуухулангийн гар бичмэлд үндэслэсэн, Ө ө Ү ү үсэгтэй${tugTxt} фонт. Зөвхөн хувийн хэрэглээнд үнэгүй.`;
  } else {
    title = `${e.family} фонт татах — Ө, Ү үсэгтэй, үнэгүй | MonFont`;
    desc = `${e.family} фонт Ө ө Ү ү үсэгтэй${tugTxt}, нээлттэй лицензтэй (${e.lic}) тул зар сурталчилгаа, лого, хэвлэл, видео, вэбэд үнэгүй ашиглаж болно.`;
  }
  const stack = fontStack(e);
  const bold = e.preview === "gf" && !!gfWeights(e).bold;
  const similar = similarFonts(e);
  let head = fontHead(e);
  head += smallHead(similar.filter(x => x !== e));

  const chips = [`<li>${esc(catWord(e.cat))}</li>`];
  if (e.designers) chips.push(`<li>${esc(e.kind === "mn" ? `${e.designers} · ${S.mnAdditions}` : e.designers)}</li>`);
  chips.push(`<li class="ok">Ө ө Ү ү ✓</li>`);
  if (e.tug) chips.push(`<li>₮ тэмдэгтэй</li>`);
  if (e.lic === S.personal) chips.push(`<li>${esc(S.licPersonal)}</li>`);
  if (e.axes.length) chips.push(`<li>Variable</li>`);
  if (e.kind === "mn") chips.push(`<li>MN хувилбар</li>`, `<li>${esc(e.basedOn)} фонт дээр суурилсан</li>`);
  if (e.kind === "windows" || e.alsoWindows) chips.push(`<li>Windows-тэй ирдэг</li>`);

  // Get it
  let get;
  const dl = e.kind === "windows" ? null : downloads(e.slug);
  if (dl) get = `<a class="btn primary" data-get="${e.slug}" href="${esc(e.url)}" target="_blank" rel="noopener">Татах</a>`;
  else if (e.kind === "windows") get = ext(e.url, "Microsoft-ын хуудсыг үзэх", "btn primary");
  else get = ext(e.url, /^https:\/\/fonts\.google\.com\//.test(e.url) ? "Google Fonts-оос татах" : "Эх сурвалжаас татах", "btn primary");
  const open = `<a class="btn" href="/?font=${e.slug}">MonFont дээр нээх</a>`;

  // Licence
  let lic;
  if (e.kind === "windows") {
    lic = `<span class="badge info">${esc(S.libWin)}</span>
<p>${esc(S.vWin)}</p>
<dl class="facts"><dt>${esc(S.fLicense)}</dt><dd>Microsoft Windows</dd><dt>${esc(S.fLicenseUrl)}</dt><dd>${ext(K.MS_FAQ, "Microsoft Font FAQ")}</dd><dt>${esc(S.fSource)}</dt><dd>${ext(e.url, e.url.replace(/^https:\/\//, ""))}</dd></dl>`;
  } else {
    const licUrl = K.LICENSE_URLS[e.lic], own = e.lic === S.personal;
    lic = `<span class="badge ${own ? "warn" : "ok"}">${esc(own ? S.licPersonal : S.licFree[e.lic])}</span>
<p>${esc(e.note ? e.note.mn : S.vFree[e.lic])}${e.note ? `</p>\n<p>${esc(S.noteAsk)}: ${mail(e.note.ask)}` : ""}${e.alsoWindows ? " Энэ фонт Windows-тэй ч хамт ирдэг." : ""}</p>
<dl class="facts">${e.designers ? `<dt>${esc(S.fDesigner)}</dt><dd>${esc(e.kind === "mn" ? `${e.designers} · ${S.mnAdditions}` : e.designers)}</dd>` : ""}<dt>${esc(S.fLicense)}</dt><dd>${licUrl ? ext(licUrl, e.lic) : esc(own ? S.licPersonal : e.lic)}</dd><dt>${esc(S.fSource)}</dt><dd>${ext(e.kind === "mn" ? K.MN_REPO : e.url, (e.kind === "mn" ? K.MN_REPO : e.url).replace(/^https:\/\//, ""))}</dd></dl>`;
  }
  if (!e.note) lic += `\n<p class="muted">${esc(S.libLicNote)}</p>`;

  // Every style on its own (assets/get.js saves each under its real name)
  let files = "";
  if (dl) {
    const zipNote = dl.f?.length === 1 ? "Фонт лицензийнхээ хамт ZIP файлаар татагдана. Утсан дээр .ttf файл нь шууд татагдана."
      : dl.f ? "Бүх зузаан, лицензийн хамт нэг ZIP файлаар татагдана." : "Эх сурвалжийн файл шууд татагдана.";
    files = `<section class="box" id="download"><h2>Татах</h2>
<p>Дээрх «Татах» товчийг дарна уу. ${zipNote}</p>
${dl.f ? `<h3>${esc(S.filesH)}</h3>\n<ul class="files">${singles(dl.f).map(([name, url]) => `<li><a href="${esc(url)}" data-file="${esc(name.split("/").pop())}" rel="noopener">${esc(styleOf(name))}</a></li>`).join("")}</ul>\n<p class="muted">${esc(S.filesNote)}</p>` : ""}
<p class="muted">Эх сурвалж: ${ext(e.url, e.url.replace(/^https?:\/\//, ""))}</p>
</section>\n`;
  }

  const moguls = (mogulAlts.get(e.family.toLowerCase()) || []).slice().sort((a, b) => byName(a[0], b[0]));
  const mogulSec = moguls.length ? `<section><h2>${esc(S.mfReplaces)}</h2>
<p>Mogul багцын эдгээр фонтын оронд ${esc(e.family)} фонтыг ашиглаж болно.</p>
<ul class="links">${moguls.map(r => `<li><a href="${mogulUrl(r)}">Mogul ${esc(r[0])}</a></li>`).join("")}</ul></section>\n` : "";

  const crumbs = [["MonFont", "/"], ["Фонтууд", "/font/"], [e.family, fontUrl(e)]];
  const body = `<h1>${esc(e.family)}</h1>
<p class="lead">${esc(desc)}</p>
<ul class="meta">${chips.join("")}</ul>
${previewBlock(e, stack, { bold })}
<div class="btns">${get}${open}</div>
${files}<section class="box"><h2>Лиценз</h2>
${lic}
</section>
${mogulSec}<section><h2>Төстэй фонтууд</h2>
<ul class="cards">${similar.map(x => fontCard(x, SENTENCE)).join("")}</ul></section>`;
  write(fontUrl(e), page({ url: fontUrl(e), title, desc, crumbs, head, body, section: "/font/", script: true }));
}
for (const e of LIB) fontPage(e);
if (unlisted.length) console.log(`note: no complete list of similar fonts for ${unlisted.length} (${unlisted.slice(0, 5).join(", ")}${unlisted.length > 5 ? " …" : ""}): run tools/make_similar.py`);

// font index
{
  const free = LIB.filter(e => e.kind === "free"), mnE = LIB.filter(e => e.kind === "mn");
  const win = LIBRARY.fonts.filter(e => e.kind === "windows").map(e => LIB_BY_NAME.get(e.family.toLowerCase()));
  const group = (h, status, list) => `<section><h2>${esc(h)} <span class="muted">${list.length}</span></h2>
<p>${esc(status)}</p>
${CAT_ORDER.map(c => { const l = list.filter(e => e.cat === c).sort((a, b) => byName(a.family, b.family)); return l.length ? `<h3>${esc(catWord(c))}</h3>\n<ul class="links">${l.map(e => `<li><a href="${fontUrl(e)}">${esc(e.family)}</a>${e.tug ? " <small>₮</small>" : ""}</li>`).join("")}</ul>` : ""; }).filter(Boolean).join("\n")}
</section>`;
  const c = LIBRARY.counts;
  const desc = `Ө ө Ү ү үсэг бүрэн ${c.free} үнэгүй фонт, Ө, Ү үсэг нэмсэн ${c.mn} MN хувилбар, Windows-тэй ирдэг ${c.windows} фонт. Фонт бүрийн лиценз, татах холбоос, жишээ.`;
  const body = `<h1>Монгол үсэгтэй фонтууд</h1>
<p class="lead">${esc(desc)}</p>
<ul class="az"><li><a href="#free">${esc(S.libFree)}</a></li><li><a href="#mn">MN хувилбар</a></li><li><a href="#windows">${esc(S.libWin)}</a></li></ul>
<div id="free">${group(S.libFree, S.libFreeStatus.trim(), free)}</div>
<div id="mn">${group("MN хувилбар", S.libMnStatus, mnE)}</div>
<div id="windows">${group(S.libWin, S.libWinStatus, win)}</div>`;
  write("/font/", page({ url: "/font/", title: "Ө, Ү үсэгтэй бүх фонт: лиценз, татах холбоос | MonFont", desc, crumbs: [["MonFont", "/"], ["Фонтууд", "/font/"]], body, section: "/font/" }));
}

// ---------- Mogul pages ----------
const realShort = r => r[9] || r[1];
const mogulLicClass = c => c === "fc" || c === "o" ? "ok" : c === "w" ? "info" : c === "c" || c === "fp" ? "warn" : "";
const WINDOWS_FAMS = new Map(LIBRARY.fonts.filter(e => e.kind === "windows").map(e => [e.family.toLowerCase(), e]));
const bySameOriginal = new Map();
for (const r of MOGUL_ROWS) { const k = realShort(r).toLowerCase(); if (!bySameOriginal.has(k)) bySameOriginal.set(k, []); bySameOriginal.get(k).push(r); }
for (const r of MOGUL_ROWS) {
  const name = "Mogul " + r[0], url = mogulUrl(r), real = realShort(r), guess = r[8] === "l";
  const licWord = S.mLic[r[4]] || S.mLic.u;
  const alt = r[7] ? LIB_BY_NAME.get(r[7].toLowerCase()) : null;
  const first = `Энэ фонт нь ${real} фонтын нэрийг өөрчилсөн хуулбар${guess ? " байж магадгүй" : ""}.`;
  const desc = `${name} нь ${real} фонтын нэрийг өөрчилсөн хуулбар${guess ? " байж магадгүй" : ""}. Эх фонтын лиценз: ${licWord}.` + (r[7] ? ` Үнэгүй орлох фонт: ${r[7]}.` : "");
  const lead = r[7] ? S.mogulLead : S.mogulLead.replace(/\s*Монгол үсэгтэй, үнэгүй орлох фонтыг доор санал болгов\.$/, "");
  const rows = [];
  const row = (k, v) => { if (v) rows.push(`<dt>${esc(k)}</dt><dd>${v}</dd>`); };
  row(S.mfOrig, esc(r[1] + (guess ? ` (${S.mogulGuess})` : "")));
  row(S.mfDesigner, esc(r[2]));
  row(S.mfMaker, esc(r[3]));
  row(S.mfLic, esc(licWord));
  if (r[5]) row(S.mfSource, ext(r[5], r[5].replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "")));
  if (S.mOy[r[6]]) row(S.mfOy, esc(S.mOy[r[6]]));
  if (r[7]) row(S.mfAlt, alt ? `<a href="${fontUrl(alt)}">${esc(alt.family)}</a>` : esc(r[7]));
  let licExtra = "";
  if (r[4] === "w") {
    const base = WINDOWS_FAMS.get(real.toLowerCase());
    licExtra = `<p>Microsoft нь Windows-ын фонтыг өөрчлөхийг зөвшөөрдөггүй.${base ? ` Оронд нь Windows-тэй хамт ирдэг жинхэнэ <a href="${fontUrl(LIB_BY_NAME.get(base.family.toLowerCase()))}">${esc(base.family)}</a> фонтыг ашиглаарай: Ө, Ү бүрэн бий.` : ""}</p>\n`;
  }
  const siblings = (bySameOriginal.get(real.toLowerCase()) || []).filter(x => x !== r).sort((a, b) => byName(a[0], b[0]));
  let head = "";
  if (alt) head += smallHead([alt]);
  const body = `<h1>${esc(name)}</h1>
<p class="lead">${esc(first)}</p>
<p>${esc(lead)}</p>
${previewBlock(null, { css: `${cssName(name)}, sans-serif`, local: true }, { localName: name })}
<section class="box"><h2>Жинхэнэ нэр, лиценз</h2>
<span class="badge ${mogulLicClass(r[4])}">${esc(S.mfLic)}: ${esc(licWord)}</span>
<p>${esc(S.licMogulT)}</p>
${licExtra}<dl class="facts">${rows.join("")}</dl>
<p class="muted">${esc(S.mogulLicNote)}</p>
</section>
${alt ? `<section><h2>${esc(S.mfAlt)}</h2>
<p>Монгол үсэгтэй, зар сурталчилгаанд ашиглаж болох фонт:</p>
<ul class="cards">${fontCard(alt, SENTENCE)}</ul></section>\n` : ""}${siblings.length ? `<section><h2>Ижил эх фонттой Mogul фонтууд</h2>
<ul class="links">${siblings.map(x => `<li><a href="${mogulUrl(x)}">Mogul ${esc(x[0])}</a></li>`).join("")}</ul></section>\n` : ""}`;
  write(url, page({
    url, title: `${name} гэж ямар фонт вэ? Жинхэнэ нэр, лиценз, орлох фонт | MonFont`, desc,
    crumbs: [["MonFont", "/"], ["Mogul фонтууд", "/mogul/"], [name, url]], head, body, section: "/mogul/", script: true,
  }));
}
// Mogul index, A–Z
{
  const sorted = MOGUL_ROWS.slice().sort((a, b) => byName(a[0], b[0]));
  const letter = r => /^[a-z]/i.test(r[0]) ? r[0][0].toUpperCase() : "0–9";
  const groups = new Map();
  for (const r of sorted) { const l = letter(r); if (!groups.has(l)) groups.set(l, []); groups.get(l).push(r); }
  const keys = [...groups.keys()].sort((a, b) => (a === "0–9") - (b === "0–9") || a.localeCompare(b));
  const anchor = l => l === "0–9" ? "num" : l.toLowerCase();
  const intro = S.libMogulNote.split(/(?<=\.)\s+/).slice(0, 2).join(" ");
  const desc = `Mogul багцад ${MOGUL.rows.length} фонт бий. Үүнээс ${MOGUL_ROWS.length} фонтын жинхэнэ нэр, эх фонтын лицензийг энд харуулна.`;
  const body = `<h1>Mogul фонтууд</h1>
<p class="lead">${esc(intro)}</p>
<p>${esc(desc)}</p>
<ul class="az">${keys.map(l => `<li><a href="#${anchor(l)}">${l}</a></li>`).join("")}</ul>
${keys.map(l => `<section id="${anchor(l)}"><h2>${l}</h2>
<ul class="links">${groups.get(l).map(r => `<li><a href="${mogulUrl(r)}">Mogul ${esc(r[0])}</a> <small>${esc(realShort(r))}</small></li>`).join("")}</ul></section>`).join("\n")}
<p class="muted">${esc(S.mogulLicNote)}</p>`;
  write("/mogul/", page({ url: "/mogul/", title: `Mogul фонтууд гэж юу вэ? ${MOGUL_ROWS.length} фонтын жинхэнэ нэр | MonFont`, desc, crumbs: [["MonFont", "/"], ["Mogul фонтууд", "/mogul/"]], body, section: "/mogul/" }));
}

// ---------- collections ----------
{
  const data = readJson(COLLECTIONS, "collections");
  const cols = data && Array.isArray(data.collections) ? data.collections : [];
  const done = [];
  for (const c of cols) {
    const slug = slugOf(c.slug || mnText(c.name) || "");
    const name = mnText(c.name);
    if (!slug || !name) { console.log("note: collection without slug or name skipped"); continue; }
    if (done.some(d => d.slug === slug)) throw new Error("collection slug clash: " + slug);
    const fonts = [];
    for (const fam of c.fonts || []) {
      const e = LIB_BY_NAME.get(String(fam).toLowerCase());
      if (e) fonts.push(e); else console.log(`note: collection ${slug}: "${fam}" is not in the library, left out`);
    }
    const sample = mnText(c.sample) || SENTENCE;
    const blurb = mnText(c.blurb);
    const url = `/collection/${slug}/`;
    const desc = blurb || `${name}: Ө, Ү үсэгтэй ${fonts.length} фонт.`;
    const body = `<h1>${esc(name)}</h1>
${blurb ? `<p class="lead">${esc(blurb)}</p>\n` : ""}<section class="preview" aria-label="Жишээ текст"><input id="try" type="text" placeholder="Өөрийн текстээ бичээд үзээрэй" aria-label="Жишээ текст" autocomplete="off"><p class="note">Доорх ${fonts.length} фонт бүгд Ө ө Ү ү үсэгтэй.</p></section>
<ul class="cards">${fonts.map(e => fontCard(e, sample, fontStack(e).local ? `<span class="d">${esc(localNote(e))}</span>` : "", true)).join("")}</ul>`;
    write(url, page({ url, title: `${name} — Ө, Ү үсэгтэй фонтууд | MonFont`, desc, crumbs: [["MonFont", "/"], ["Цуглуулга", "/collection/"], [name, url]], head: fontsHead(fonts), body, section: "/collection/", script: true }));
    done.push({ slug, name, blurb, n: fonts.length });
  }
  const body = `<h1>Фонтын цуглуулга</h1>
<p class="lead">Ажлын төрлөөр нь сонгосон, Ө ө Ү ү үсэгтэй фонтууд.</p>
${done.length ? `<ul class="cards">${done.map(d => `<li><a href="/collection/${d.slug}/"><span class="s">${esc(d.name)}</span>${d.blurb ? `<span class="d">${esc(d.blurb)}</span>` : ""}<span class="n">${d.n} фонт</span></a></li>`).join("")}</ul>` : "<p>Удахгүй нэмэгдэнэ.</p>"}`;
  write("/collection/", page({ url: "/collection/", title: "Фонтын цуглуулга: Ө, Ү үсэгтэй фонтууд | MonFont", desc: "Ажлын төрлөөр нь сонгосон, Ө ө Ү ү үсэгтэй фонтын цуглуулгууд.", crumbs: [["MonFont", "/"], ["Цуглуулга", "/collection/"]], body, section: "/collection/", noindex: !done.length }), { sitemap: done.length > 0 });
}

// ---------- guides ----------
{
  const files = fs.existsSync(GUIDES) ? fs.readdirSync(GUIDES).filter(f => f.endsWith(".json")).sort() : [];
  if (!files.length) console.log(`note: no guides in ${path.relative(ROOT, GUIDES)}, skipping guide pages`);
  const done = [];
  for (const f of files) {
    const g = JSON.parse(fs.readFileSync(path.join(GUIDES, f), "utf8"));
    const slug = slugOf(g.slug || f.replace(/\.json$/, ""));
    const title = mnText(g.title);
    if (!slug || !title) { console.log(`note: guide ${f} has no slug or title, skipped`); continue; }
    const intro = mnText(g.intro), desc = mnText(g.description) || intro.split(/(?<=\.)\s/)[0] || title;
    const updated = /^\d{4}-\d{2}-\d{2}$/.test(g.updated || "") ? g.updated : DATE;
    const paras = t => String(t).split(/\n{2,}/).map(p => `<p>${esc(p.trim())}</p>`).join("\n");
    const sections = (g.sections || []).map(s => {
      const steps = (s.steps || []).map(st => {
        const text = mnText(st), note = mnText(st && st.note);
        return text ? `<li>${esc(text)}${note ? `<span class="tip">${esc(note)}</span>` : ""}</li>` : "";
      }).filter(Boolean);
      const body = mnText(s.body) || mnText(s.text);
      return `<section>${mnText(s.heading) ? `<h2>${esc(mnText(s.heading))}</h2>` : ""}
${body ? paras(body) + "\n" : ""}${steps.length ? `<ol class="steps">${steps.join("")}</ol>\n` : ""}${mnText(s.note) ? `<p class="section-note">${esc(mnText(s.note))}</p>\n` : ""}</section>`;
    }).join("\n");
    const sources = (g.sources || []).filter(s => s && /^https?:\/\//.test(s.url || ""));
    const url = `/guide/${slug}/`;
    const body = `<h1>${esc(title)}</h1>
<p class="muted">Шинэчилсэн: ${esc(updated)}</p>
${intro ? `<div class="lead">${paras(intro)}</div>\n` : ""}${sections}
${sources.length ? `<section><h2>Эх сурвалж</h2>\n<ul class="sources">${sources.map(s => `<li>${ext(s.url, s.title || s.url)}</li>`).join("")}</ul></section>\n` : ""}<div class="btns"><a class="btn primary" href="/font/">Ө, Ү үсэгтэй фонт олох</a><a class="btn" href="/">MonFont нээх</a></div>`;
    write(url, page({ url, title: `${title} | MonFont`, desc, crumbs: [["MonFont", "/"], ["Заавар", "/guide/"], [title, url]], body, section: "/guide/" }), { lastmod: updated });
    done.push({ slug, title, desc });
  }
  done.sort((a, b) => byName(a.title, b.title));
  const body = `<h1>Заавар</h1>
<p class="lead">Ө ө Ү ү үсэгтэй фонтыг апп, програмдаа суулгаж ашиглах заавар.</p>
${done.length ? `<ul class="cards">${done.map(d => `<li><a href="/guide/${d.slug}/"><span class="s">${esc(d.title)}</span><span class="d">${esc(d.desc)}</span></a></li>`).join("")}</ul>` : "<p>Удахгүй нэмэгдэнэ.</p>"}`;
  write("/guide/", page({ url: "/guide/", title: "Фонт суулгах, ашиглах заавар | MonFont", desc: "Ө ө Ү ү үсэгтэй фонтыг апп, програмдаа суулгаж ашиглах заавар.", crumbs: [["MonFont", "/"], ["Заавар", "/guide/"]], body, section: "/guide/", noindex: !done.length }), { sitemap: done.length > 0 });
}

// ---------- 404, robots, sitemap ----------
write("/404.html", page({
  url: "/404.html", title: "Хуудас олдсонгүй | MonFont", desc: "Энэ хаягаар хуудас олдсонгүй.", noindex: true,
  body: `<h1>Хуудас олдсонгүй</h1>
<p class="lead">Энэ хаягаар хуудас байхгүй байна. Хаягаа шалгах эсвэл доорх холбоосоор орно уу.</p>
<div class="btns"><a class="btn primary" href="/">Нүүр хуудас руу буцах</a><a class="btn" href="/font/">Бүх фонт</a><a class="btn" href="/mogul/">Mogul фонтууд</a></div>`,
}), { sitemap: false });
fs.writeFileSync(path.join(ROOT, "robots.txt"), "User-agent: *\nAllow: /\n\nSitemap: https://monfont.space/sitemap.xml\n");
const xml = `<?xml version="1.0" encoding="UTF-8"?>
<!-- index.html ${HOME} -->
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${sitemap.map(u => `<url><loc>${esc(u.loc)}</loc><lastmod>${u.lastmod}</lastmod></url>`).join("\n")}
</urlset>
`;
fs.writeFileSync(path.join(ROOT, "sitemap.xml"), xml);

const total = written.font + written.mogul + written.collection + written.guide + written.other;
console.log(`pages: font ${written.font}, mogul ${written.mogul}, collection ${written.collection}, guide ${written.guide}, other ${written.other} (total ${total}, ${(bytes / 1048576).toFixed(2)} MB)`);
console.log(`sitemap: ${sitemap.length} URLs, ${sitemap.filter(u => u.lastmod === DATE).length} dated ${DATE}, the others keep their date`);
