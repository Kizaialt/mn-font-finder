/* The ready-made category bundles, and the sizes the site shows before a download. After adding fonts
   (tools/make_downloads.py), run all three; each does only what is new:

     node tools/make_bundles.mjs sizes             data/sizes.json: {slug: [Regular and Bold, every style, files id]} in bytes,
                                                   and a 1 behind them when the font has an italic with Ө ө Ү ү (0: its italic lacks them)
     node tools/make_bundles.mjs zips <folder>     <folder>/MonFont-*.zip and data/bundles.json (font files are kept in <folder>/cache)
     node tools/make_bundles.mjs upload <folder>   puts the ZIPs that changed on the GitHub release; then push the site

   The ZIPs are too big for this repository, so they live on one release with fixed addresses. The same fonts always
   give the same ZIP, so an unchanged category is not uploaded again. Which files are Regular and Bold is decided by
   assets/get.js itself (after a change of basics() there, first take the fonts it changes out of data/sizes.json). A font whose files are gone is left out and named; the rest go on. */
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import zlib from "node:zlib";
import crypto from "node:crypto";
import { execFile, execFileSync } from "node:child_process";
import { promisify } from "node:util";

const REPO = "Kizaialt/mn-font-finder", TAG = "bundles";
const RELEASE = `https://github.com/${REPO}/releases/download/${TAG}/`;
const sha = (kind, x) => crypto.createHash(kind).update(x).digest("hex");
const gh = (...a) => execFileSync("gh", a, { encoding: "utf8", maxBuffer: 1 << 28, stdio: ["ignore", "pipe", "pipe"] });
const ROOT = path.resolve(import.meta.dirname, "..");
const read = f => JSON.parse(fs.readFileSync(path.join(ROOT, f), "utf8"));
const run = promisify(execFile);
const CATS = { S: ["Sans-serif", "Sans serif"], D: ["Display", "Чимэглэлтэй / Display"], R: ["Serif", "Serif"], H: ["Handwriting", "Гар бичмэл / Handwriting"], M: ["Monospace", "Monospace"] };

const page = { window: {}, document: { documentElement: { lang: "mn" }, addEventListener() {} }, matchMedia: () => ({ matches: false }) };
vm.runInNewContext(fs.readFileSync(path.join(ROOT, "assets/get.js"), "utf8"), page);
const { basics, fileName, readme } = page.window.MonGet;

// Free to use in ads and to pass on; a font for personal use only stays out of every bundle
const fonts0 = read("data/library.json").fonts.filter(e => e.kind === "free" || e.kind === "mn").map(e => ({ ...e, get: read(`data/get/${e.slug}.json`) }));
const fonts = fonts0.filter(e => e.lic !== "Personal use only").sort((a, b) => a.family.localeCompare(b.family, "en"));
let inside = fonts.filter(e => e.get.f), outside = fonts.filter(e => !e.get.f);

async function pool(list, n, job) {
  let next = 0;
  await Promise.all(Array.from({ length: n }, async () => { while (next < list.length) await job(list[next++]); }));
}
// GitHub's file server and jsDelivr have the same files: they take turns when one refuses
const RAW = /^https:\/\/raw\.githubusercontent\.com\/([^/]+\/[^/]+)\/([^/]+)\/(.+)$/;
async function ask(url, job, options) {
  const m = RAW.exec(url), hosts = m ? [url, `https://cdn.jsdelivr.net/gh/${m[1]}@${m[2]}/${m[3]}`] : [url];
  for (let k = 0; ; k++) {
    try {
      const r = await fetch(hosts[k % hosts.length], { signal: AbortSignal.timeout(90000), ...options });
      if (!r.ok) throw new Error("HTTP " + r.status);
      return await job(r);
    } catch (e) {
      if (k >= (/HTTP 40[34]/.test(e.message) ? 1 : 7)) throw new Error(`${url}: ${e.message}`);
      await new Promise(done => setTimeout(done, 400 * (k + 1)));
    }
  }
}

async function sizes() {
  const file = path.join(ROOT, "data/sizes.json"), old = fs.existsSync(file) ? read("data/sizes.json") : {}, out = {}, size = new Map(), bad = [];
  const all = fonts0.filter(e => e.get.f).map(e => ({ ...e, id: sha("sha1", JSON.stringify(e.get.f)).slice(0, 6) }));
  const fresh = all.filter(e => old[e.slug]?.[2] !== e.id), urls = [...new Set(fresh.flatMap(e => e.get.f.map(f => f[1])))];
  // GitHub lists a whole repository with its file sizes in one answer; Google's files are asked one by one
  const repos = new Map();
  for (const u of urls) { const m = RAW.exec(u); if (m) { const k = m[1] + "/git/trees/" + m[2]; if (!repos.has(k)) repos.set(k, []); repos.get(k).push([u, decodeURIComponent(m[3])]); } }
  await Promise.all([
    pool([...repos], 8, async ([k, list]) => {
      try {
        const { stdout } = await run("gh", ["api", `repos/${k}?recursive=1`], { encoding: "utf8", maxBuffer: 1 << 28 });
        const has = new Map(JSON.parse(stdout).tree.map(x => [x.path, x.size]));
        for (const [u, p] of list) if (has.get(p)) size.set(u, has.get(p));
      } catch { /* asked one by one below */ }
    }),
    pool(urls.filter(u => !RAW.test(u)), 40, async u => {
      try { size.set(u, await ask(u, r => { const n = +r.headers.get("content-length"); if (!n || r.headers.get("content-encoding")) throw new Error("no size"); return n; }, { method: "HEAD", headers: { "accept-encoding": "identity" } })); } catch { /* below */ }
    }),
  ]);
  await pool(urls.filter(u => !size.has(u)), 16, async u => {
    try { size.set(u, await ask(u, async r => (await r.arrayBuffer()).byteLength)); } catch (e) { bad.push(e.message); }
  });
  const sum = files => files.reduce((a, f) => a + size.get(f[1]), 0);
  for (const e of all) {
    if (old[e.slug]?.[2] === e.id) out[e.slug] = old[e.slug];
    else if (e.get.f.every(f => size.has(f[1]))) out[e.slug] = [sum(basics(e.get.f)), sum(e.get.f), e.id];
  }
  // Search finds fonts with an italic; the plainest italic file is opened to see that it has the letters
  const italic = f => /italic|oblique/i.test(f[0].split("/").pop()), plainest = (a, b) => /\[|VF|variable/i.test(a[0]) - /\[|VF|variable/i.test(b[0]) || a[0].length - b[0].length;
  await pool(all.filter(e => out[e.slug] && out[e.slug][3] === undefined && e.get.f.some(italic)), 16, async e => {
    try { out[e.slug][3] = +hasLetters(await ask(e.get.f.filter(italic).sort(plainest)[0][1], async r => Buffer.from(await r.arrayBuffer()))); } catch (err) { bad.push(err.message); }
  });
  fs.writeFileSync(file, JSON.stringify(out) + "\n");
  console.log(`${fresh.length} new or changed fonts, ${urls.length} files; ${Object.keys(out).length} of ${all.length} fonts have a size, ${Object.values(out).filter(x => x[3]).length} an italic`);
  if (bad.length) console.log("GONE:", bad.join("\n"));
}

// ---------- ZIP, written straight to disk ----------
function zipFile(file) {
  const fd = fs.openSync(file, "w"), dir = [];
  let at = 0;
  const put = b => { fs.writeSync(fd, b); at += b.length; };
  return {
    add(name, { raw, crc, size }) {
      const n = Buffer.from(name, "utf8"), h = Buffer.alloc(30), c = Buffer.alloc(46);
      h.writeUInt32LE(0x04034B50, 0); h.writeUInt16LE(20, 4); h.writeUInt16LE(0x0800, 6); h.writeUInt16LE(8, 8); h.writeUInt16LE(0x5C21, 12);   // 2026-01-01: the same fonts give the same ZIP
      h.writeUInt32LE(crc, 14); h.writeUInt32LE(raw.length, 18); h.writeUInt32LE(size, 22); h.writeUInt16LE(n.length, 26);
      c.writeUInt32LE(0x02014B50, 0); c.writeUInt16LE(20, 4); h.copy(c, 6, 4, 30); c.writeUInt32LE(at, 42);
      dir.push(c, n);
      put(h); put(n); put(raw);
    },
    close() {
      const start = at, d = Buffer.concat(dir), e = Buffer.alloc(22);
      put(d);
      if (dir.length / 2 > 65535 || at > 0xFFFFFFFF) throw new Error("too big for a plain ZIP");
      e.writeUInt32LE(0x06054B50, 0); e.writeUInt16LE(dir.length / 2, 8); e.writeUInt16LE(dir.length / 2, 10); e.writeUInt32LE(d.length, 12); e.writeUInt32LE(start, 16);
      put(e); fs.closeSync(fd);
      return at;
    },
  };
}
const pack = data => ({ raw: zlib.deflateRawSync(data, { level: 6 }), crc: zlib.crc32(data), size: data.length });

const intro = (title, n, left) => `MonFont: ${title}
${n} фонт. Фонт бүрийн энгийн (Regular), тод (Bold) хувилбар лицензтэйгээ.

Бүгдийг битгий суулгаарай: олон зуун фонт Word, Photoshop-ыг удаашруулна. Хэрэгтэйгээ л сонгоорой.
Суулгах: фонтын файл дээр хулганы баруун товчийг дараад Install сонгоно.

${n} fonts, Regular and Bold of each, with their licences.
Don't install them all: hundreds of fonts slow down Word and Photoshop. Pick the ones you need.
To install: right-click a font file and choose Install.

https://monfont.space
${left.length ? `
Эдгээр фонтыг зөвхөн эх сурвалжаас нь татна (${left.length}):
These download only from their makers' pages (${left.length}):

${left.map(e => `${e.family}\n  https://monfont.space/font/${e.slug}/`).join("\n")}
` : ""}`;

// Some families have the Mongolian letters in Regular but not in Bold: such a file stays out
function hasLetters(b) {
  const tables = b.readUInt16BE(4);
  let cmap = 0;
  for (let i = 0; i < tables; i++) if (b.toString("latin1", 12 + i * 16, 16 + i * 16) === "cmap") cmap = b.readUInt32BE(20 + i * 16);
  const maps = Array.from({ length: b.readUInt16BE(cmap + 2) }, (_, i) => cmap + b.readUInt32BE(cmap + 8 + i * 8));
  const glyph = (m, c) => {
    const format = b.readUInt16BE(m);
    if (format === 12) {
      for (let i = 0, n = b.readUInt32BE(m + 12); i < n; i++) { const g = m + 16 + i * 12; if (c >= b.readUInt32BE(g) && c <= b.readUInt32BE(g + 4)) return b.readUInt32BE(g + 8) + c - b.readUInt32BE(g); }
    } else if (format === 4) {
      const x2 = b.readUInt16BE(m + 6), end = m + 14, start = end + x2 + 2, delta = start + x2, range = delta + x2;
      for (let i = 0; i < x2; i += 2) {
        if (c > b.readUInt16BE(end + i)) continue;
        const from = b.readUInt16BE(start + i), r = b.readUInt16BE(range + i), d = b.readUInt16BE(delta + i);
        if (c < from) return 0;
        const g = r ? b.readUInt16BE(range + i + r + 2 * (c - from)) : c;
        return g || !r ? (g + d) & 0xFFFF : 0;
      }
    }
    return 0;
  };
  return [..."ӨөҮү"].every(ch => maps.some(m => glyph(m, ch.codePointAt(0))));
}

async function zips(folder) {
  const cache = path.join(folder, "cache"), at = u => path.join(cache, sha("sha1", u));
  fs.mkdirSync(cache, { recursive: true });
  for (const e of inside) e.files = basics(e.get.f);
  const urls = [...new Set(inside.flatMap(e => e.files.map(f => f[1])))].filter(u => !fs.existsSync(at(u))), bad = [];
  await pool(urls, 24, async u => {
    try {
      const b = await ask(u, async r => Buffer.from(await r.arrayBuffer()));
      if (![0x00010000, 0x4F54544F, 0x74727565].includes(b.readUInt32BE(0))) throw new Error(u + ": not a font");
      fs.writeFileSync(at(u) + ".part", b); fs.renameSync(at(u) + ".part", at(u));
    } catch (e) { bad.push(e.message); }
  });
  console.log(urls.length, "files to download,", bad.length, "failed");
  // A font that is really gone (404) is left out; anything else is the connection, and is worth another run
  if (bad.some(m => !/HTTP 40[34]$/.test(m))) { console.log(bad.join("\n"), "\nRun again: finished files are kept."); process.exitCode = 1; return; }
  const gone = inside.filter(e => e.files.some(f => !fs.existsSync(at(f[1]))));
  if (gone.length) console.log("GONE, left out:", gone.map(e => e.slug).join(" "));
  inside = inside.filter(e => !gone.includes(e));
  for (const e of inside) {
    const good = e.files.filter(f => hasLetters(fs.readFileSync(at(f[1]))));
    if (good.length < e.files.length) console.log("no Ө Ү, left out:", e.files.filter(f => !good.includes(f)).map(f => f[0]).join(" "));
    e.files = good;
  }
  inside = inside.filter(e => e.files.length);

  const everything = zipFile(path.join(folder, "MonFont-All.zip")), out = {}, crlf = s => Buffer.from("\ufeff" + s.replace(/\n/g, "\r\n"));
  const noLicence = [];
  for (const [cat, [file, title]] of Object.entries(CATS)) {
    const list = inside.filter(e => e.cat === cat), left = outside.filter(e => e.cat === cat), z = zipFile(path.join(folder, `MonFont-${file}.zip`));
    z.add("README.txt", pack(crlf(intro(title, list.length, left))));
    for (const e of list) {
      const dir = fileName(e.family) + "/", put = (name, data) => { const p = pack(data); z.add(dir + name, p); everything.add(`${file}/${dir}${name}`, p); };
      for (const [name, url] of e.files) put(name, fs.readFileSync(at(url)));
      if (e.get.l) put(e.get.l[0], Buffer.from(e.get.l[1])); else noLicence.push(`${e.slug}:${e.lic}`);
      put("README.txt", Buffer.from(readme(e.get).replace(/\n/g, "\r\n")));
    }
    out[cat] = { n: list.length, size: z.close(), url: `${RELEASE}MonFont-${file}.zip` };
  }
  everything.add("README.txt", pack(crlf(intro("Бүх фонт / All fonts", inside.length, outside))));
  out.all = { n: inside.length, left: outside.length, size: everything.close(), url: `${RELEASE}MonFont-All.zip` };
  fs.writeFileSync(path.join(ROOT, "data/bundles.json"), JSON.stringify(out, null, 1) + "\n");
  console.log(out, "left out:", outside.length, "without a licence file:", noLicence.length, noLicence.join(" "));
}

function upload(folder) {
  const want = Object.values(read("data/bundles.json")).map(b => path.join(folder, b.url.split("/").pop()));
  try { gh("release", "view", TAG, "-R", REPO); }
  catch { gh("release", "create", TAG, "-R", REPO, "--latest=false", "--title", "MonFont bundles", "--notes", "Ready-made ZIPs for the download menu on https://monfont.space. Rebuilt when fonts are added (tools/make_bundles.mjs)."); }
  const there = new Map(JSON.parse(gh("api", `repos/${REPO}/releases/tags/${TAG}`)).assets.map(a => [a.name, a.digest]));
  for (const f of want) {
    const same = there.get(path.basename(f)) === "sha256:" + sha("sha256", fs.readFileSync(f));
    if (!same) {   // under another name first, then swapped: the download works all the while
      const name = path.basename(f), next = f + ".new";
      fs.rmSync(next, { force: true }); fs.linkSync(f, next);
      gh("release", "upload", TAG, next, "-R", REPO, "--clobber");
      fs.rmSync(next);
      const assets = JSON.parse(gh("api", `repos/${REPO}/releases/tags/${TAG}`)).assets, id = n => assets.find(x => x.name === n)?.id;
      if (id(name)) gh("api", "-X", "DELETE", `repos/${REPO}/releases/assets/${id(name)}`);
      gh("api", "-X", "PATCH", `repos/${REPO}/releases/assets/${id(name + ".new")}`, "-f", `name=${name}`);
    }
    console.log(path.basename(f), same ? "unchanged" : "uploaded");
  }
}

const [what, folder] = process.argv.slice(2);
if (what === "sizes") await sizes();
else if (what === "zips" && folder) await zips(folder);
else if (what === "upload" && folder) upload(folder);
else console.log("node tools/make_bundles.mjs sizes | zips <folder> | upload <folder>");
