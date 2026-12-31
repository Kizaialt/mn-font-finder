// Check that every site-absolute link in the built pages resolves to a file in the repo.
//   node tools/check_links.mjs
// Crawls index.html, 404.html and every .html under font/, mogul/, collection/, guide/, en/; checks each href/src
// that starts with "/" (not "//"), plus every <loc> in sitemap.xml. "/?font=…" and other query links count
// when their path exists. Exits non-zero on any broken link.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const SITE = "https://monfont.space";
const files = ["index.html", "404.html"].filter(f => fs.existsSync(path.join(ROOT, f)));
const walk = dir => {
  for (const d of fs.readdirSync(path.join(ROOT, dir), { withFileTypes: true })) {
    const rel = dir + "/" + d.name;
    if (d.isDirectory()) walk(rel); else if (d.name.endsWith(".html")) files.push(rel);
  }
};
for (const d of ["font", "mogul", "collection", "guide", "en"]) if (fs.existsSync(path.join(ROOT, d))) walk(d);

const exists = new Map();
function resolves(url) {
  let p = url.replace(/[?#].*$/, "");
  try { p = decodeURIComponent(p); } catch { return false; }
  if (exists.has(p)) return exists.get(p);
  const abs = path.join(ROOT, ...p.split("/").filter(Boolean));
  let ok = false;
  if (abs.startsWith(ROOT)) {
    try {
      const st = fs.statSync(abs);
      ok = st.isDirectory() ? fs.existsSync(path.join(abs, "index.html")) : !p.endsWith("/");
    } catch { ok = false; }
  }
  exists.set(p, ok);
  return ok;
}

let links = 0;
const broken = [];
for (const f of files) {
  const html = fs.readFileSync(path.join(ROOT, f), "utf8");
  for (const m of html.matchAll(/\s(?:href|src)\s*=\s*(?:"([^"]*)"|'([^']*)')/gi)) {
    const url = (m[1] ?? m[2]).replace(/&amp;/g, "&");
    if (!url.startsWith("/") || url.startsWith("//")) continue;
    links++;
    if (!resolves(url)) broken.push(`${f}: ${url}`);
  }
  // url(/…) inside inline CSS (font previews)
  for (const m of html.matchAll(/url\((\/[^)"']+)\)/g)) {
    links++;
    if (!resolves(m[1])) broken.push(`${f}: ${m[1]}`);
  }
}
let locs = 0;
if (fs.existsSync(path.join(ROOT, "sitemap.xml"))) {
  for (const m of fs.readFileSync(path.join(ROOT, "sitemap.xml"), "utf8").matchAll(/<loc>([^<]+)<\/loc>/g)) {
    locs++;
    const u = m[1].replace(/&amp;/g, "&");
    if (!u.startsWith(SITE + "/") || !resolves(u.slice(SITE.length))) broken.push(`sitemap.xml: ${u}`);
  }
}
console.log(`checked ${files.length} pages, ${links} links, ${locs} sitemap URLs: ${broken.length} broken`);
for (const b of broken.slice(0, 50)) console.log("  BROKEN " + b);
if (broken.length > 50) console.log(`  … and ${broken.length - 50} more`);
process.exit(broken.length ? 1 : 0);
