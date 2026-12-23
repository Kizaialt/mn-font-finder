"""Everything the site shows a font with before anybody asks for the full preview. One command, after any change to the
font lists, previews/, the default sentence or a collection's sample text (then node tools/build_pages.mjs):

    python -X utf8 tools/make_small_previews.py [--all]      (only what is missing or changed, unless --all)

previews/s/NAME.woff2, previews/s/g/SLUG.woff2   the letters of the default sentence (~2 KB). Used by the static pages.
previews/p/HASH.bin                              the same and …, ~50 fonts to a file: the app fetches these ~20 files and has
                                                 every font of the library. The name is a hash, so browsers keep them for good.
previews/m/SLUG.woff2                            the whole Mongolian alphabet, Latin, digits, ₮ and everyday signs (~12 KB):
                                                 for a visitor's own text and the details view. Not made when
                                                 previews/NAME.woff2 is hardly bigger: then that one does the job.
data/previews.json                               which file that is for each font, its version and what it was made from
index.html, between the <previews> marks         the list of packs, and the first cards' fonts, so they need no request at all

Stops with an error when a font of the library lacks a file or Ө ө Ү ү. Needs: pip install fonttools brotli uharfbuzz
opentype-sanitizer. The Google Fonts families (previews/s/g/, and theirs in previews/m/) are cut by Google Fonts itself.
"""
import base64, hashlib, io, json, os, re, struct, subprocess, sys, tempfile, time, urllib.parse, urllib.request
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC, OUT, MID, PACKS, PAGE = ROOT / "previews", ROOT / "previews" / "s", ROOT / "previews" / "m", ROOT / "previews" / "p", ROOT / "index.html"
LATIN = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
SIGNS = "\"'’“”„–—…/&@#+=*$€"     # in PRESETS.full already: № «» .,:;!?-()%
INLINE = 16                        # fonts written into the page itself: the first screen of a big monitor
FIRST_PACK = 60                    # the opening fonts share one pack, asked for in <head>
PACK_MIN, PACK_MAX = 70_000, 190_000
CLOSE = 1.4                        # previews/NAME.woff2 up to this much bigger than our cut is used as it is: one file less
HEAVY = 40_000                     # fonts with this much for one text lose their spare alternates (worn typewriter letters...)
PLAIN = ["ccmp", "locl", "kern", "mark", "mkmk", "liga", "rlig", "curs", "dist"]
RECIPE = "1"                       # raise it to rebuild every pack
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"}


def preset(name):
    return re.search(rf'^\s*{name}: "([^"]+)"', PAGE.read_text(encoding="utf-8"), re.M).group(1)


def get(url):
    for k in range(5):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read()
        except Exception:
            if k == 4: raise
            time.sleep(1.5 * (k + 1))


def library():           # [{slug, family, kind, src: file name in previews/ or None, q: css2 query or None, tug}], one per font we show
    subprocess.run(["node", str(ROOT / "tools/export_lib.mjs")], check=True)
    fonts, seen = [], set()
    for f in json.loads((ROOT / "data/library.json").read_text(encoding="utf-8"))["fonts"]:
        if f["preview"] not in ("gf", "url") or f["slug"] in seen: continue
        seen.add(f["slug"])
        fonts.append({"slug": f["slug"], "family": f["family"], "kind": f["kind"], "tug": f["tug"], "q": f["q"] if f["preview"] == "gf" else None,
                      "src": Path(f["pv"]).name if f["pv"] else None})
    return fonts


def small_file(f): return OUT / f["src"] if f["src"] else OUT / "g" / (f["slug"] + ".woff2")
def digest(data, n=8): return hashlib.sha256(data).hexdigest()[:n]


def extra_letters(fonts):     # {slug: letters its collections show}
    lib = {f["family"].lower(): f["slug"] for f in fonts}
    c = json.loads((ROOT / "data/collections.json").read_text(encoding="utf-8")); out = {}
    for col in c if isinstance(c, list) else c["collections"]:
        t = col.get("sample") or ""; t = t if isinstance(t, str) else t.get("mn", "")
        for n in col["fonts"]:
            if n.lower() in lib: k = lib[n.lower()]; out[k] = out.get(k, "") + t
    return out


def letters(p):
    from fontTools.ttLib import TTFont
    with TTFont(p, lazy=True) as f: return set(f.getBestCmap())


def current(p, text, src=None):    # is the file here, with every letter its source has?
    if not p.exists(): return False
    need = set(map(ord, text))
    return (need & letters(src) if src else need) <= letters(p)


def google(job):         # Google's own subset (css2 text=), then the same clean-up as our files
    slug, q, text = job
    css = get(f"https://fonts.googleapis.com/css2?family={q}&text={urllib.parse.quote(text)}").decode()
    urls = re.findall(r"src: ?url\(([^)]+)\) format\('woff2'\)", css)
    assert len(urls) == 1, (slug, len(urls))
    return get(urls[0])


def cut(job):            # one font, one weight, only these letters
    src, out, text = job
    import ots
    from fontTools.subset import Options, Subsetter
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer
    f = TTFont(io.BytesIO(src) if isinstance(src, bytes) else src, recalcTimestamp=False); had = set(f.getBestCmap()); variable = "fvar" in f
    if variable:             # cards show one weight: 400, or the nearest the font has
        f = instancer.instantiateVariableFont(f, {a.axisTag: min(max(400, a.minValue), a.maxValue) if a.axisTag == "wght" else a.defaultValue for a in f["fvar"].axes})
    f.flavor = None; b = io.BytesIO(); f.save(b); whole = b.getvalue()
    def sub(features=None):
        f = TTFont(io.BytesIO(whole), recalcTimestamp=False); o = Options(); o.hinting = False; o.desubroutinize = True
        o.name_IDs = [0, 14]   # copyright and licence address stay in the file
        o.notdef_outline = False; o.drop_tables += ["DSIG", "FFTM", "GlyphOrder"]
        if features: o.layout_features = features
        s = Subsetter(o); s.populate(text=text); s.subset(f)
        b = io.BytesIO(); f.save(b); raw = b.getvalue(); b = io.BytesIO(); f.flavor = "woff2"; f.save(b); return raw, b.getvalue()
    raw, data = sub()
    if len(data) > HEAVY:
        lite = sub(PLAIN)
        if len(lite[1]) < .7 * len(data): raw, data = lite
    fd, tmp = tempfile.mkstemp(".ttf"); os.write(fd, raw); os.close(fd)      # the sanitizer browsers use: a file it refuses
    try: refused = ots.sanitize(tmp, capture_output=True, text=True).returncode     # would show in a fallback font
    finally: os.unlink(tmp)
    c = TTFont(io.BytesIO(raw), lazy=True).getBestCmap()
    lost = [ch for ch in set(text) if ord(ch) in had and ord(ch) not in c] + [ch + " MISSING IN THE FONT" for ch in "ӨөҮү" if ord(ch) not in had] + (["BROWSERS REFUSE IT"] if refused else [])
    out = Path(out)
    if out.parent == MID and isinstance(src, str) and not variable and os.path.getsize(src) <= CLOSE * len(data):
        out.unlink(missing_ok=True); return Path(src).relative_to(ROOT).as_posix(), lost
    out.write_bytes(data); return out.relative_to(ROOT).as_posix(), lost


def shaped(data, names, texts):     # what these texts turn into: (glyph, advance, offsets) in the page's two languages
    import uharfbuzz as hb
    font = hb.Font(hb.Face(data)); out = []
    for lang, text in [(l, t) for l in ("mn", "en") for t in texts]:
        b = hb.Buffer(); b.add_str(text); b.guess_segment_properties(); b.language = lang; hb.shape(font, b)
        out.append([(names[i.codepoint], p.x_advance, p.x_offset, p.y_offset) for i, p in zip(b.glyph_infos, b.glyph_positions)])
    return out


def exact(job):          # for a pack: only the glyphs the sentence really uses (no spare alternates), if it then still looks the same
    path, text = job; texts = [text, "…"]      # … ends a text that is cut off
    from fontTools.subset import Options, Subsetter
    from fontTools.ttLib import TTFont
    def sub(**kw):
        f = TTFont(path, recalcTimestamp=False); o = Options(); o.hinting = False; o.desubroutinize = True; o.name_IDs = [0, 14]
        o.notdef_outline = False; o.layout_closure = "glyphs" not in kw
        s = Subsetter(o); s.populate(text="".join(texts), **kw); s.subset(f); b = io.BytesIO(); f.flavor = None; f.save(b); return f, b.getvalue()
    f = TTFont(path); b = io.BytesIO(); f.flavor = None; f.save(b)
    want = shaped(b.getvalue(), f.getGlyphOrder(), texts); used = {g[0] for run in want for g in run}
    try: g, raw = sub(glyphs=used); same = shaped(raw, g.getGlyphOrder(), texts) == want
    except Exception: same = False
    if not same: g, raw = sub()
    b = io.BytesIO(); g.flavor = "woff2"; g.save(b); return b.getvalue()


def read_pack(p):        # yields (slug, source digest, font bytes)
    data = p.read_bytes(); n = struct.unpack("<I", data[4:8])[0]; at = 8 + n
    for slug, size, src in json.loads(data[8:8 + n]): yield slug, src, data[at:at + size]; at += size


def pack_up(fonts, text, file):
    """→ [(name, [slugs])], the first one with the opening fonts. A pack ends where a font's own name says so, not after
    a count, so a font added in the middle of the list changes one pack and visitors keep the rest."""
    old = {}
    for p in PACKS.glob("*.bin"):
        for slug, src, data in read_pack(p): old[slug, src] = data
    src = {f["slug"]: digest((ROOT / file[f["slug"]]).read_bytes() + (RECIPE + text).encode()) for f in fonts}
    todo = [f["slug"] for f in fonts if (f["slug"], src[f["slug"]]) not in old]; by = {f["slug"]: f for f in fonts}
    if todo:
        with ProcessPoolExecutor(6) as ex:
            for s, d in zip(todo, ex.map(exact, [(str(ROOT / file[s]), text) for s in todo], chunksize=8)): old[s, src[s]] = d
    data = {s: old[s, src[s]] for s in by}
    m = re.search(r"^const FIRST = (\[.*?\]);", PAGE.read_text(encoding="utf-8"), re.M | re.S)      # the app's suggested order, if it has one
    names = {f["family"]: f["slug"] for f in fonts}; first = [names[n] for n in json.loads(re.sub(r",\s*\]", "]", m[1]))] if m else []
    first = (first + [f["slug"] for f in fonts if f["kind"] == "free" and f["slug"] not in first])[:max(FIRST_PACK, len(first))]
    groups, cur, size = [first], [], 0; rest = [f for f in fonts if f["slug"] not in set(first)]
    for f, nxt in zip(rest, rest[1:] + [None]):
        cur.append(f["slug"]); size += len(data[f["slug"]])
        if not nxt or nxt["kind"] != f["kind"] or size > PACK_MAX or size > PACK_MIN and int(digest(f["slug"].encode()), 16) % 12 == 0:
            groups.append(cur); cur, size = [], 0
    out, keep = [], set()
    for g in groups:
        head = json.dumps([[s, len(data[s]), src[s]] for s in g], separators=(",", ":")).encode(); head += b" " * (-len(head) % 4)
        body = b"MFP1" + struct.pack("<I", len(head)) + head + b"".join(data[s] for s in g); name = digest(body, 10)
        keep.add(name + ".bin"); p = PACKS / (name + ".bin")
        if not p.exists(): p.write_bytes(body)
        out.append((name, g))
    for p in PACKS.iterdir():
        if p.name not in keep: p.unlink()
    return out, {s: base64.b64encode(data[s]).decode() for s in first[:INLINE]}, len(todo)


def write_page(packs, inline, version, text):
    raw = PAGE.read_bytes(); nl = b"\r\n" if b"\r\n" in raw[:4000] else b"\n"; t = raw.replace(b"\r\n", b"\n").decode()
    q = lambda s: json.dumps(s, ensure_ascii=False)
    rows = [f'  ["{n}", "{" ".join(s + version[s] for s in g)}"],' for n, g in packs]
    script = ["<script>", "// Built by tools/make_small_previews.py. packs: file in previews/p/, then its fonts as slug.version of previews/m/slug.woff2,",
              "// or slug!version when the font's own previews/NAME.woff2 serves for that too.",
              f"const PREVIEWS = {{ letters: {q(text)}, packs: [", *rows, "], first: {", *[f'  "{s}": "{b}",' for s, b in inline.items()], "} };", "</script>"]
    head = f'<link rel="preload" href="/previews/p/{packs[0][0]}.bin" as="fetch" crossorigin>'
    def put(t, name, body, before):
        a, b = f"<!-- {name} -->", f"<!-- /{name} -->"; block = a + "\n" + body + "\n" + b + "\n"
        if a in t: i, j = t.index(a), t.index(b) + len(b) + 1; return t[:i] + block + t[j:]
        assert t.count(before) == 1, f"index.html: no single place for the {name} block"
        return t.replace(before, block + before)
    t = put(t, "previews-head", head, '<link rel="icon"')
    t = put(t, "previews", "\n".join(script), '<script>\n"use strict";\n')
    new = t.encode().replace(b"\n", nl)
    if new != raw: PAGE.write_bytes(new)


if __name__ == "__main__":
    t0 = time.time(); every = "--all" in sys.argv
    fonts = library(); text = preset("sentence"); more = extra_letters(fonts); big = "".join(sorted(set(preset("full") + LATIN + SIGNS)))
    assert set(text) <= set(big), "the default sentence has letters previews/m/ lacks"
    for d in (OUT / "g", MID, PACKS): d.mkdir(parents=True, exist_ok=True)
    absent = [f["src"] for f in fonts if f["src"] and not (SRC / f["src"]).exists()]
    if absent: sys.exit(f"no previews/ file for: {absent}")

    # what has to be cut again
    want = lambda f: "".join(sorted(set(text + more.get(f["slug"], "")))); own = lambda f: SRC / f["src"] if f["src"] else None
    state = ROOT / "data/previews.json"; was = json.loads(state.read_text(encoding="utf-8")) if state.exists() else {}
    if every or was.get("letters") != big: was = {}
    old = was.get("fonts", {}); made = {f["slug"]: digest(own(f).read_bytes() if f["src"] else f["q"].encode()) for f in fonts}
    ok = lambda f: (e := old.get(f["slug"])) and e["from"] == made[f["slug"]] and (p := ROOT / e["file"]).exists() and digest(p.read_bytes()) == e["is"]
    jobs = []
    for f in fonts:
        redo = not ok(f)
        if every or not current(small_file(f), want(f), own(f)) or (f["src"] and f["slug"] in old and redo): jobs.append((f, small_file(f), want(f)))
        if redo: jobs.append((f, MID / (f["slug"] + ".woff2"), big))
    with ThreadPoolExecutor(8) as ex: got = list(ex.map(lambda j: str(own(j[0])) if j[0]["src"] else google((j[0]["slug"], j[0]["q"], j[2])), jobs))
    with ProcessPoolExecutor(6) as ex: done = list(ex.map(cut, [(g, str(j[1]), j[2]) for g, j in zip(got, jobs)], chunksize=4)) if jobs else []
    bad = [f"{j[0]['family']} ({d[0]}): {' '.join(d[1])}" for j, d in zip(jobs, done) if d[1]]
    file = {s: e["file"] for s, e in old.items()} | {j[0]["slug"]: d[0] for j, d in zip(jobs, done) if j[1].parent == MID}
    for f in fonts:
        have = letters(ROOT / file[f["slug"]])
        lost = [c for c in "ӨөҮү" + ("₮" if f["tug"] else "") if ord(c) not in have]
        if lost: bad.append(f"{f['family']}: {file[f['slug']]} has no {' '.join(lost)}")
    if bad: sys.exit("PROBLEMS:\n" + "\n".join(bad))

    # files of fonts that are gone
    here = {small_file(f) for f in fonts} | {ROOT / file[f["slug"]] for f in fonts}
    for p in [*OUT.rglob("*.woff2"), *MID.iterdir()]:
        if p not in here: p.unlink()

    info = {s: {"from": made[s], "file": file[s], "is": digest((ROOT / file[s]).read_bytes())} for s in sorted(made)}
    version = {s: ("." if e["file"].startswith("previews/m/") else "!") + base64.urlsafe_b64encode(bytes.fromhex(e["is"]))[:4].decode() for s, e in info.items()}
    packs, inline, cuts = pack_up(fonts, text, file)
    state.write_text("{\n" + f' "letters": {json.dumps(big, ensure_ascii=False)},\n "fonts": {{\n' + ",\n".join(f'  "{s}": {json.dumps(e | {"v": version[s][1:]})}' for s, e in info.items()) + "\n }\n}\n", encoding="utf-8", newline="\n")
    write_page(packs, inline, version, big)
    kb = lambda d, g="*": sum(p.stat().st_size for p in d.rglob(g) if p.is_file()) // 1024
    print(f"{len(fonts)} fonts: {len(jobs)} files cut, {cuts} packed. Tiny files {kb(OUT)} KB; {len(packs)} packs {kb(PACKS)} KB; "
          f"previews/m {len(list(MID.iterdir()))} files, {kb(MID)} KB; in the page {sum(map(len, inline.values())) // 1024} KB; {time.time() - t0:.0f} s")
