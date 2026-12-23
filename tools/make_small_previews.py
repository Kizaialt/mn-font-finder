"""Tiny WOFF2 files for the library cards: previews/s/NAME.woff2 holds only the letters of the default
sentence (PRESETS.sentence in index.html). The full preview is fetched when a visitor types other letters.
Fonts of a collection (data/collections.json) also get the letters of that collection's sample text.
The Google Fonts families of GALLERY_DATA get one as well (previews/s/g/SLUG.woff2), cut by Google Fonts itself.

    python -X utf8 tools/make_small_previews.py [--all]      (only missing or outdated files unless --all)
"""
import io, json, os, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC, OUT = ROOT / "previews", ROOT / "previews" / "s"


def sentence():
    return re.search(r'^\s*sentence: "([^"]+)"', (ROOT / "index.html").read_text(encoding="utf-8"), re.M).group(1)


UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"}


def get(url):
    for k in range(5):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read()
        except Exception:
            if k == 4: raise
            time.sleep(1.5 * (k + 1))


def google_rows():       # (slug, css2 family query) of every Google family, slug as in slugOf() of index.html
    t = (ROOT / "index.html").read_text(encoding="utf-8"); t = t[t.index("const GALLERY_DATA = ["):]; t = t[:t.index("\n];")]
    return [(slug_of(r[0]), r[1]) for r in (json.loads(l.strip().rstrip(",")) for l in t.splitlines() if l.strip().startswith('["'))]


def slug_of(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def extra_letters():     # {file name without .woff2 (g/SLUG for Google families): letters its collections show}
    lib = {f["family"].lower(): f for f in json.loads((ROOT / "data/library.json").read_text(encoding="utf-8"))["fonts"] if f["kind"] != "windows"}
    c = json.loads((ROOT / "data/collections.json").read_text(encoding="utf-8")); out = {}
    for col in c if isinstance(c, list) else c["collections"]:
        t = col.get("sample") or ""; t = t if isinstance(t, str) else t.get("mn", "")
        for n in col["fonts"]:
            f = lib.get(n.lower())
            if f: k = Path(f["pv"]).stem if f.get("pv") else "g/" + slug_of(n); out[k] = out.get(k, "") + t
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
    return slug, get(urls[0])


def small(job):
    src, out, text = job
    from fontTools.subset import Options, Subsetter
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer
    name = Path(out).name; src = io.BytesIO(src) if isinstance(src, bytes) else src
    f = TTFont(src); had = set(f.getBestCmap())
    if "fvar" in f:          # cards show one weight: 400, or the nearest the font has
        f = instancer.instantiateVariableFont(f, {a.axisTag: min(max(400, a.minValue), a.maxValue) if a.axisTag == "wght" else a.defaultValue for a in f["fvar"].axes})
    o = Options(); o.flavor = "woff2"; o.hinting = False; o.desubroutinize = True; o.name_IDs = [0, 14];   # copyright and licence address stay in the file
    o.notdef_outline = False; o.drop_tables += ["DSIG", "FFTM", "GlyphOrder"]
    s = Subsetter(o); s.populate(text=text); s.subset(f); f.flavor = "woff2"; f.save(out)
    c = TTFont(out, lazy=True).getBestCmap()
    return name, os.path.getsize(out), [ch for ch in set(text) if ord(ch) in had and ord(ch) not in c] + [ch + " MISSING IN THE FONT" for ch in "ӨөҮү" if ord(ch) not in had]


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True); text = sentence(); more = extra_letters(); every = "--all" in sys.argv
    want = lambda k: "".join(sorted(set(text + more.get(k, "")))); srcs = sorted(SRC.glob("*.woff2")); names = {p.name for p in srcs}
    for p in OUT.glob("*.woff2"):
        if p.name not in names: p.unlink()
    jobs = [(str(p), str(OUT / p.name), want(p.stem)) for p in srcs if every or not current(OUT / p.name, want(p.stem), p) or (OUT / p.name).stat().st_mtime < p.stat().st_mtime]
    G = OUT / "g"; G.mkdir(exist_ok=True); rows = google_rows()
    for p in G.glob("*.woff2"):
        if p.stem not in {r[0] for r in rows}: p.unlink()
    with ThreadPoolExecutor(8) as ex: got = list(ex.map(google, [(a, q, want("g/" + a)) for a, q in rows if every or not current(G / (a + ".woff2"), want("g/" + a))]))
    jobs += [(data, str(G / (slug + ".woff2")), want("g/" + slug)) for slug, data in got]
    with ProcessPoolExecutor(6) as ex: done = list(ex.map(small, jobs, chunksize=8))
    bad = [d for d in done if d[2]]; tot = sum(p.stat().st_size for p in OUT.rglob("*.woff2"))
    print(f"small previews: {len(done)} written, {len(list(OUT.rglob('*.woff2')))} in all, {tot / 1024:.0f} KB; full previews {sum(p.stat().st_size for p in srcs) / 1024:.0f} KB; letters lost: {bad}")
    sys.exit(bool(bad))
