/* One-click font downloads, like Google Fonts: every style and the licence in one ZIP.
   The ZIP is put together here, in the visitor's browser, from the font's official files. Which files those are
   is in data/get/<slug>.json (tools/make_downloads.py). Used by index.html and the /font/ pages.

     <a data-get="lobster" href="source page">Татах</a>                the whole family
     <a data-file="Lobster-Regular.ttf" href="file url">Regular</a>    one file, saved under its real name
     MonGet.lacks(m), MonGet.lacksIn(m, style)                         which styles lack letters ("m", tools/make_styles.py), in words
     MonGet.many(slugs, progress, { basic, name })                     several families in one ZIP (basic: Regular and Bold)

   Without JavaScript, or when a download fails, the links still open the source. */
(() => {
  const TEXT = {
    mn: { done: "Татагдлаа ✓", source: "Эх сурвалж ↗", fail: "Татаж чадсангүй. Дахин дарвал эх сурвалж нь нээгдэнэ.",
      no: w => `${w === "mn" ? "монгол үсэг" : w === "₮" ? "₮ тэмдэг" : (w[1] ? [...w].join(" ") : `«${w}»`) + " үсэг"} алга`, who: w => w === "*" ? "Энэ фонтод" : (w === "i" ? "Налуу" : w) + " хувилбарт" },
    en: { done: "Downloaded ✓", source: "Source ↗", fail: "The download failed. Click again to open the source.",
      no: w => `no ${w === "mn" ? "Mongolian letters" : w === "₮" || w[1] ? [...w].join(" ") : `“${w}”`}`, who: w => w === "*" ? "This font has" : w === "i" ? "The italics have" : w.replace(/, ([^,]+)$/, " and $1") + (w.includes(",") ? " have" : " has") },
  };
  const tx = () => TEXT[document.documentElement.lang === "en" ? "en" : "mn"];
  const phone = matchMedia("(pointer: coarse)").matches;
  const fileName = s => s.trim().replace(/[^\p{L}\p{N}.-]+/gu, "_");

  // Some networks cut a connection to the file server at random. A cut download starts again, up to four times,
  // before the link gives up. An address that does not exist is not asked for again.
  const WAIT = [300, 800, 1800, 3500];
  async function again(job) {
    for (let k = 0; ; k++) {
      try { return await job(); }
      catch (e) {
        if (e.final || k === WAIT.length || navigator.onLine === false) throw e;
        await new Promise(done => setTimeout(done, WAIT[k]));
      }
    }
  }
  function must(r) {
    if (r.ok) return r;
    throw Object.assign(new Error("HTTP " + r.status), { final: r.status < 500 && r.status !== 429 });
  }

  const cache = new Map();
  function info(slug) {
    if (!cache.has(slug)) {
      const p = again(async () => must(await fetch(`/data/get/${slug}.json`)).json());
      p.catch(() => cache.delete(slug));
      cache.set(slug, p);
    }
    return cache.get(slug);
  }

  // Most files live on GitHub's file server, which now and then refuses nearly everything it is asked from Mongolia
  // (503 from its Hong Kong side). jsDelivr serves the same files, so the two take turns; the one that failed goes last.
  const RAW = /^https:\/\/raw\.githubusercontent\.com\/([^/]+\/[^/]+)\/([^/]+)\/(.+)$/;
  let rawDown = false;
  function read(url, tick) {
    const m = RAW.exec(url);
    if (!m) return again(() => readOnce(url, tick));
    const hosts = [url, `https://cdn.jsdelivr.net/gh/${m[1]}@${m[2]}/${m[3]}`];
    if (rawDown) hosts.reverse();
    let k = 0;
    const next = async () => {
      const u = hosts[k++ % 2];
      try { return await readOnce(u, tick); }
      catch (e) { if (u === url) rawDown = true; throw e; }
    };
    return next().catch(() => again(() => next().catch(e => { throw Object.assign(e, { final: false }); })));   // the other host at once, then again()
  }
  async function readOnce(url, tick) {
    const r = must(await fetch(url, { referrerPolicy: "no-referrer" }));
    const total = +r.headers.get("content-length") || 0, reader = r.body.getReader(), parts = [];
    let got = 0;
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      parts.push(value);
      got += value.length;
      if (total) tick(Math.min(got / total, 1));
    }
    tick(1);
    const out = new Uint8Array(got);
    let at = 0;
    for (const p of parts) { out.set(p, at); at += p.length; }
    return out;
  }

  // Four files at a time; progress is the average over all files. The first failure stops the rest.
  async function readAll(urls, progress) {
    const out = new Array(urls.length), part = new Array(urls.length).fill(0);
    let next = 0, failed = false;
    await Promise.all(Array.from({ length: Math.min(4, urls.length) }, async () => {
      while (next < urls.length && !failed) {
        const i = next++;
        try { out[i] = await read(urls[i], p => { part[i] = p; progress(part.reduce((a, b) => a + b, 0) / urls.length); }); }
        catch (e) { failed = true; throw e; }
      }
    }));
    return out;
  }

  // ---------- ZIP (stored, not compressed) ----------
  const CRC = new Uint32Array(256).map((_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xEDB88320 ^ (n >>> 1) : n >>> 1; return n; });
  function crc32(d) {
    let c = ~0;
    for (let i = 0; i < d.length; i++) c = CRC[(c ^ d[i]) & 255] ^ (c >>> 8);
    return ~c >>> 0;
  }
  function zip(entries) {
    const now = new Date(), body = [], dir = [], enc = new TextEncoder();
    const time = now.getHours() << 11 | now.getMinutes() << 5 | now.getSeconds() >> 1;
    const date = (now.getFullYear() - 1980) << 9 | (now.getMonth() + 1) << 5 | now.getDate();
    let at = 0, dirSize = 0;
    for (const [name, data] of entries) {
      const n = enc.encode(name), d = typeof data === "string" ? enc.encode(data) : data;
      // version 2.0, UTF-8 names, stored, time, date, crc, size, size, name length, no extra field
      const common = new DataView(new ArrayBuffer(26));
      [[0, 20], [2, 0x0800], [4, 0], [6, time], [8, date], [22, n.length], [24, 0]].forEach(([o, v]) => common.setUint16(o, v, true));
      [[10, crc32(d)], [14, d.length], [18, d.length]].forEach(([o, v]) => common.setUint32(o, v, true));
      const tail = new DataView(new ArrayBuffer(14));
      tail.setUint32(10, at, true);
      body.push(new Uint8Array([0x50, 0x4B, 3, 4]), common.buffer, n, d);
      dir.push(new Uint8Array([0x50, 0x4B, 1, 2, 20, 0]), common.buffer, tail.buffer, n);
      at += 30 + n.length + d.length;
      dirSize += 46 + n.length;
    }
    const end = new DataView(new ArrayBuffer(22));
    end.setUint32(0, 0x06054B50, true);
    end.setUint16(8, entries.length, true);
    end.setUint16(10, entries.length, true);
    end.setUint32(12, dirSize, true);
    end.setUint32(16, at, true);
    return new Blob([...body, ...dir, end.buffer], { type: "application/zip" });
  }

  function save(blob, name) {
    const a = document.createElement("a"), url = URL.createObjectURL(blob);
    a.href = url;
    a.download = name;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  }
  function open(url) {
    const a = document.createElement("a");
    a.href = url;
    a.rel = "noopener noreferrer";
    if (!/\.zip$/i.test(url)) a.target = "_blank";
    a.click();
  }

  // m: [["Bold, Bold Italic", "ӨөҮү"], ["i", "₮"]]: "i" is all italics, "*" the whole font, "mn" most of the alphabet
  const lacks = (m, { no, who } = tx()) => (m || []).map(([w, l]) => `${who(w)} ${no(l)}.`).join(" ");
  const plain = s => s.toLowerCase().replace(/[^a-z0-9]/g, "");
  const lacksIn = (m, style) => (m || []).find(([w]) => w === "*" || (w === "i" ? /italic|oblique/i.test(style) : w.split(", ").some(x => plain(x) === plain(style))))?.[1];

  const readme = d => `${d.n}

Эх сурвалж / Source: ${d.u}
Лиценз / License: ${d.c}

Windows дээр суулгах: фонтын файл дээр хулганы баруун товчийг дараад Install сонгоно.
Install on Windows: right-click the font file and choose Install.
${d.m ? `\n${lacks(d.m, TEXT.mn)}\n${lacks(d.m, TEXT.en)}\n` : ""}
https://monfont.space
`;
  const entries = (d, data, folder = "") => [
    ...d.f.map(([name], i) => [folder + name, data[i]]),
    ...(d.l ? [[folder + d.l[0], d.l[1]]] : []),
    [folder + "README.txt", readme(d).replace(/\n/g, "\r\n")],
  ];

  async function family(slug, progress) {
    const d = await info(slug);
    if (!d.f) { open(d.z || d.u); return !!d.z; }   // false: only the source page opened
    const data = await readAll(d.f.map(x => x[1]), progress);
    // a phone's font picker wants the .ttf itself, so a family with one file is not zipped there
    if (phone && d.f.length === 1) save(new Blob([data[0]], { type: "font/ttf" }), d.f[0][0]);
    else save(zip(entries(d, data)), fileName(d.n) + ".zip");
    return true;
  }

  // Regular and Bold of a family; everything if it has neither (a single style, or only a variable file)
  function basics(files) {
    const names = styles(files), pick = is => files.filter(f => is.test(names.get(f[0]))).sort((a, b) => a[0].length - b[0].length)[0];
    const bold = pick(/^(?!.*(Extra|Ultra|Semi|Demi) Bold$).*\bBold$/), regular = pick(/\bRegular$/) || (bold && (pick(/\b(Roman|Normal|Book)$/) || pick(/\bMedium$/)));
    const two = [regular, bold].filter(Boolean);
    return two.length ? two : singles(files);
  }

  // Several families, one folder each. Returns the slugs that could not go in and have to be downloaded on their own.
  async function many(slugs, progress, { basic = false, name = "MonFont" } = {}) {
    const got = (await Promise.all(slugs.map(s => info(s).catch(() => null)))).map(d => basic && d?.f ? { ...d, f: basics(d.f) } : d);
    const inside = got.filter(d => d?.f), left = slugs.filter((s, i) => !got[i]?.f), done = inside.map(() => 0), files = [];
    // Three families at a time. One that will not come (a cut connection) is left out and named; the others still arrive.
    let next = 0;
    await Promise.all([1, 2, 3].map(async () => {
      while (next < inside.length) {
        const i = next++, d = inside[i];
        const show = p => { done[i] = p; progress(done.reduce((a, b) => a + b, 0) / inside.length); };
        try { files[i] = entries(d, await readAll(d.f.map(x => x[1]), show), fileName(d.n) + "/"); }
        catch { left.push(slugs[got.indexOf(d)]); show(1); }
      }
    }));
    if (inside.length && !files.some(Boolean)) throw new Error("nothing arrived");
    if (inside.length) save(zip(files.filter(Boolean).flat()), name + ".zip");
    return left;
  }

  // Shows progress in the link itself; a failed link turns into a plain link to the source.
  async function run(a, job) {
    if (a.getAttribute("aria-busy") === "true") return;
    const label = a.textContent;
    a.setAttribute("aria-busy", "true");
    a.style.minWidth = a.offsetWidth + "px";
    a.textContent = "0%";
    try {
      const saved = await job(p => { a.textContent = Math.round(p * 100) + "%"; });
      a.textContent = saved ? tx().done : label;
      setTimeout(() => { a.textContent = label; a.style.minWidth = ""; }, 2500);
    } catch {
      delete a.dataset.get;
      delete a.dataset.file;
      a.removeAttribute("download");
      a.target = "_blank";
      a.textContent = tx().source;
      a.title = tx().fail;
      if (typeof window.toast === "function") window.toast(tx().fail);
    } finally {
      a.removeAttribute("aria-busy");
    }
  }

  document.addEventListener("click", ev => {
    const a = ev.target.closest?.("a[data-get], a[data-file]");
    if (!a || ev.button || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey) return;
    ev.preventDefault();
    const slug = a.dataset.get, file = a.dataset.file;
    if (typeof window.track === "function") window.track("get-" + (slug || file));
    run(a, slug ? p => family(slug, p) : async p => { save(new Blob([await read(a.href, p)], { type: "font/ttf" }), file); return true; });
  });

  // "Lobster-BoldItalic.ttf" → "Bold Italic", "Roboto[wght].ttf" → "Variable", "static/Inter_24pt-Bold.ttf" → "24pt Bold",
  // and the less tidy "MunsonBold.ttf", "munson-bold-italic.ttf", "Munson Serif - Bold.ttf"
  const WEIGHT = "(?:(?:(?:extra|ultra|semi|demi) ?)?(?:light|bold|black)|hairline|thin|book|regular|roman|normal|medium|heavy)";
  const TAIL = new RegExp(` (${WEIGHT} ?(?:italic|oblique)?|italic|oblique)$`, "i"), PREFIX = /\b(extra|ultra|semi|demi)(?=light|bold|black)/gi, SLANT = new RegExp(`(${WEIGHT})(?=italic|oblique)`, "gi");
  const apart = s => s.replace(/[-_]+/g, " ").replace(/([a-z\d])([A-Z])/g, "$1 $2").replace(/ +/g, " ").trim();
  const tidy = s => apart(s).replace(SLANT, "$1 ").replace(PREFIX, "$1 ").replace(/(^| )[a-z]/g, c => c.toUpperCase());
  // File names that say something else than the style, or nothing
  const ODD = { "Arpic-Sans": "Regular", "Lentariso-Re": "Regular", "Liber-Struct": "Regular", "MaokenAssortedSans-Lite": "Regular", "PocketGull-Inline": "Regular", "Yftoow-R": "Regular", "pico-8": "Regular",
    "tic-80": "Bold", "LioraChip10x12_260928": "Bold", "Level": "Medium", "Cooldown-Lab": "Variable" };
  function styleOf(path) {
    const s = path.split("/").pop().replace(/\.(ttf|otf)$/i, "");
    if (/\[|variable|[-_]vf(#\d+)?$/i.test(s)) return /italic/i.test(s) ? "Variable Italic" : "Variable";
    if (ODD[s]) return ODD[s];
    const m = s.match(/^[^-_]*_?([^-]*)-([A-Za-z0-9]+)$/) || apart(s).match(TAIL);
    return m ? tidy(m.slice(1).join(" ")) : "Regular";
  }
  // The names of a family's files next to each other: Map(path → name), no name twice
  function styles(files) {
    const all = files.map(f => f[0]), stem = p => p.split("/").pop().split("-")[0], stems = [...new Set(all.map(stem))], out = new Map();
    const raw = all.map(p => {
      if (all.includes("static/" + p)) return "Variable";      // SudoMN-Regular.ttf beside static/SudoMN-Regular.ttf
      const s = styleOf(p), more = stems.filter(x => x !== stem(p) && stem(p).startsWith(x)).map(x => stem(p).slice(x.length)).find(x => /^[A-Z]/.test(x));
      return more && /-(Regular|Italic)\./.test(p) ? tidy(more) + (/Italic$/.test(s) ? " Italic" : "") : s;      // GiphursExtraBlack-Italic.ttf beside Giphurs-Italic.ttf
    });
    raw.forEach((s, i) => {
      if (s === "Regular Italic" && !raw.includes("Italic")) s = "Italic";
      let name = s;
      for (let k = 2; [...out.values()].includes(name); k++) name = `${s} ${k}`;
      out.set(all[i], name);
    });
    return out;
  }

  // The files worth listing one by one: a family with many widths or sizes (Inter_24pt-Bold.ttf) shows only its main one
  function singles(files) {
    if (files.length <= 24) return files;
    const group = ([path]) => (path.split("/").pop().match(/^[^_-]*_([^-]*)-/) || ["", ""])[1];
    const count = new Map(), names = styles(files);
    for (const f of files) count.set(group(f), (count.get(group(f)) || 0) + 1);
    const variable = f => /^Variable/.test(names.get(f[0]));
    const plain = files.some(f => !variable(f) && group(f) === "");
    const main = plain ? "" : [...count].filter(([g]) => g).sort((a, b) => b[1] - a[1] || a[0].length - b[0].length)[0]?.[0];
    return files.filter(f => variable(f) || group(f) === main);
  }

  window.MonGet = { info, many, styleOf, styles, singles, basics, fileName, readme, lacks, lacksIn, lackWords: w => tx().no(w) };
})();
