// Export the font library from index.html to data/library.json without running the app.
//   node tools/export_lib.mjs
// Finds each `const NAME = …;` declaration the library needs, evaluates only those literals in node:vm,
// and builds one record per font exactly like the app's LIB (index.html, "const LIB = [").
// Also exports the app's own Mongolian wording that the static pages reuse (strings), so the pages
// never drift from the app's words. Exits non-zero unless the counts are free 338, mn 124, windows 15.
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const html = fs.readFileSync(path.join(ROOT, "index.html"), "utf8");
const EXPECT = { free: 338, mn: 124, windows: 15 };

// Index just past the end of the statement that starts at `from` (the `;` at bracket depth 0),
// skipping strings, template literals (with ${…}) and comments.
function statementEnd(src, from) {
  let depth = 0;
  const tpl = [];   // stack of bracket depths at which a template literal resumes after ${…}
  for (let i = from; i < src.length; i++) {
    const c = src[i];
    if (c === "/" && src[i + 1] === "/") { i = src.indexOf("\n", i); if (i < 0) break; continue; }
    if (c === "/" && src[i + 1] === "*") { i = src.indexOf("*/", i + 2) + 1; continue; }
    if (c === '"' || c === "'") {
      for (i++; i < src.length && src[i] !== c; i++) if (src[i] === "\\") i++;
      continue;
    }
    if (c === "`" || (c === "}" && tpl.length && tpl[tpl.length - 1] === depth)) {
      if (c === "}") tpl.pop();
      // inside a template literal: run to the closing backtick or the next ${
      for (i++; i < src.length; i++) {
        if (src[i] === "\\") { i++; continue; }
        if (src[i] === "`") break;
        if (src[i] === "$" && src[i + 1] === "{") { tpl.push(depth); i++; break; }
      }
      continue;
    }
    if (c === "(" || c === "[" || c === "{") depth++;
    else if (c === ")" || c === "]" || c === "}") depth--;
    else if (c === ";" && depth === 0) return i + 1;
  }
  throw new Error("unterminated statement at " + from);
}
function decl(name) {
  const m = new RegExp(`^const ${name} = `, "m").exec(html);
  if (!m) throw new Error(`const ${name} not found in index.html`);
  return { start: m.index, end: statementEnd(html, m.index) };
}

const NAMES = ["MS_FAQ", "OFL_URL", "MN_REPO", "MN_CDN", "MN_RAW", "MN_ZIP", "MN_STYLES", "MN_ROOT_FILES", "GALLERY_DATA", "EXTRA_FREE",
  "WINDOWS_LIB", "MN_LIB", "PRESETS", "PANGRAMS", "CAT_KEY", "GF_LICENSE", "LICENSE_URLS", "I18N"];
const parts = [];
for (const n of NAMES) {
  const d = decl(n);
  let code = html.slice(d.start, d.end);
  if (n === "MN_STYLES") {
    // the statements right after MN_STYLES copy its styles to more families; keep them, up to the next const
    const next = html.indexOf("\nconst ", d.end);
    code += html.slice(d.end, next);
  }
  parts.push(code);
}
const ctx = vm.createContext({});
vm.runInContext(parts.join("\n") + "\n;globalThis.__out = { MS_FAQ, OFL_URL, MN_REPO, MN_CDN, MN_ZIP, MN_STYLES, MN_ROOT_FILES, GALLERY_DATA, EXTRA_FREE, WINDOWS_LIB, MN_LIB, PRESETS, PANGRAMS, CAT_KEY, GF_LICENSE, LICENSE_URLS, I18N };", ctx);
const C = ctx.__out;

const parseAxes = s => s ? s.split(" ").map(x => { const [tag, min, max, def] = x.split(":"); return { tag, min: +min, max: +max, def: +def }; }) : [];
const slugOf = s => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
const mnFiles = z => !C.MN_STYLES[z] ? [] : C.MN_STYLES[z].split(" ").map(style => ({
  style: style.replace(/([a-z])([A-Z])/g, "$1 $2"),
  url: `${C.MN_CDN}build/${z}/${C.MN_ROOT_FILES.has(z) ? "" : "static/"}${z}-${style}.ttf`,
}));

// Same fields and order as LIB in index.html; null for fields a kind doesn't have, so every record has one shape.
const blank = { kind: null, family: null, slug: null, cat: null, tug: false, axes: [], lic: null, designers: null, styles: null, q: null,
  url: null, pv: null, preview: null, basedOn: null, zip: null, ttf: null, files: [] };
const rec = o => ({ ...blank, ...o, slug: slugOf(o.family) });
const fonts = [
  ...C.GALLERY_DATA.map(([family, q, cat, tug, axes, lic, designers, styles]) => rec({
    kind: "free", family, q, cat, tug: !!tug, axes: parseAxes(axes), lic: C.GF_LICENSE[lic] || "OFL",
    designers, styles: styles ? styles.split(" ") : ["400"],
    url: "https://fonts.google.com/specimen/" + family.replace(/ /g, "+"), preview: "gf",
  })),
  ...C.EXTRA_FREE.map(([family, cat, tug, lic, url, pv, designers]) => rec({
    kind: "free", family, cat, tug: !!tug, lic, url, designers, pv: pv ? `previews/${pv}.woff2` : null, preview: pv ? "url" : "local",
  })),
  ...C.WINDOWS_LIB.map(([family, cat, tug, variable, url]) => rec({
    kind: "windows", family, cat, tug: !!tug, axes: variable ? [{ tag: "wght" }] : [], url, preview: "local",
  })),
  ...C.MN_LIB.map(([family, basedOn, cat, tug, axes, file, zip, designers, get, lic]) => {
    const ax = parseAxes(axes);
    for (const a of ax) if (a.tag === "wght") a.def = Math.min(Math.max(400, a.min), a.max);
    return rec({
      kind: "mn", family, basedOn, cat, tug: !!tug, axes: ax, lic: lic || "OFL", designers, url: get || C.MN_ZIP + zip + ".zip",
      zip, ttf: file.startsWith("https:") ? file : C.MN_CDN + file, pv: `previews/${zip}.woff2`, preview: "url", files: mnFiles(zip),
    });
  }),
];

const counts = { free: 0, mn: 0, windows: 0 };
for (const f of fonts) counts[f.kind]++;
// Two different families must never share a slug. The same family listed twice (Cascadia Code and
// Cascadia Mono are both on Google Fonts and in Windows) shares one page; build_pages merges them.
const seen = new Map();
for (const f of fonts) {
  if (!f.slug) throw new Error("empty slug for " + f.family);
  const other = seen.get(f.slug);
  if (other && other.family !== f.family) throw new Error(`slug clash: "${f.family}" and "${other.family}" → ${f.slug}`);
  if (other) console.log(`same family twice, one page: ${f.family} (${other.kind} + ${f.kind})`);
  else seen.set(f.slug, f);
}

// The app's Mongolian wording the pages reuse. Functions are called here so the JSON holds plain text.
const mn = C.I18N.mn;
const lics = [...new Set(fonts.map(f => f.lic).filter(Boolean))].sort();
const strings = {
  cat: Object.fromEntries(Object.entries(C.CAT_KEY).map(([k, key]) => [k, { mn: mn[key], en: C.I18N.en[key] }])),
  vFree: Object.fromEntries(lics.map(l => [l, mn.vFree(l)])),
  licFree: Object.fromEntries(lics.map(l => [l, mn.licFree(l)])),
  vWin: mn.vWin, licWin: mn.licWin, licFreeT: mn.licFreeT, libLicNote: mn.libLicNote, licInfo: mn.licInfo,
  mnAdditions: mn.mnAdditions, filesH: mn.filesH, filesNote: mn.filesNote, libFree: mn.libFree, libWin: mn.libWin,
  mogulLead: mn.mogulLead, mogulLeadNone: mn.mogulLeadNone, mogulLicNote: mn.mogulLicNote, mogulGuess: mn.mogulGuess,
  mogulNoPreview: mn.mogulNoPreview, libMogulNote: mn.libMogulNote, licMogul: mn.licMogul, licMogulT: mn.licMogulT,
  mfOrig: mn.mfOrig, mfDesigner: mn.mfDesigner, mfMaker: mn.mfMaker, mfLic: mn.mfLic, mfSource: mn.mfSource,
  mfOy: mn.mfOy, mfAlt: mn.mfAlt, mfReplaces: mn.mfReplaces, mLic: mn.mLic, mOy: mn.mOy,
  fDesigner: mn.fDesigner, fLicense: mn.fLicense, fLicenseUrl: mn.fLicenseUrl, fSource: mn.fSource, tugT: mn.tugT,
  footer: mn.footer,
  libFreeStatus: mn.libFreeStatus(counts.free, null), libMnStatus: mn.libMnStatus(counts.mn), libWinStatus: mn.libWinStatus(counts.windows),
};

const out = {
  source: "index.html",
  counts,
  constants: { MS_FAQ: C.MS_FAQ, OFL_URL: C.OFL_URL, MN_REPO: C.MN_REPO, MN_CDN: C.MN_CDN, MN_ZIP: C.MN_ZIP, LICENSE_URLS: C.LICENSE_URLS, PRESETS: C.PRESETS, PANGRAMS: C.PANGRAMS },
  strings,
  fonts,
};
fs.mkdirSync(path.join(ROOT, "data"), { recursive: true });
fs.writeFileSync(path.join(ROOT, "data", "library.json"), JSON.stringify(out, null, 1) + "\n");
console.log(`library.json: free ${counts.free}, mn ${counts.mn}, windows ${counts.windows} (total ${fonts.length})`);
const bad = Object.entries(EXPECT).filter(([k, n]) => counts[k] !== n);
if (bad.length) { console.error("UNEXPECTED COUNTS: " + bad.map(([k, n]) => `${k} ${counts[k]} (expected ${n})`).join(", ")); process.exit(1); }
