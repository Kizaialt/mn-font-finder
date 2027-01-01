"""Which other languages a font can write: data/langs.json, for the font pages, the details view and the language filter.
Run after the font files in data/get/ changed (tools/make_downloads.py), then node tools/build_pages.mjs:

    python -X utf8 tools/make_langs.py <folder>     (pip install fonttools; font files are kept in <folder>/cache, the same
                                                    folder as for tools/make_bundles.mjs zips, so they are downloaded once)

Read are the files people get: the upright Regular and Bold of a family, as assets/get.js picks them, or its variable file.
A language counts only when every one of them has all its letters, capital and small, the Russian alphabet with Ё included,
and none of them is an empty glyph. A font without files of its own, or whose files did not arrive, is not in the list at
all: the site then says nothing about it. «files» names the addresses that were read; tools/build_pages.mjs compares it.
The same files always give the same list.
"""
import hashlib, json, subprocess, sys, time, urllib.request
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUSSIAN = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"
MONGOLIAN = "ӨҮ"
LANGS = {"kk": "ӘҒҚҢӨҰҮҺІ", "bua": "ӨҮҺ", "tyv": "ҢӨҮ", "xal": "ӘҖҢӨҮҺ", "ky": "ҢӨҮ", "tt": "ӘҖҢӨҮҺ"}   # Kazakh, Buryat, Tuvan, Kalmyk, Kyrgyz, Tatar
# The choice of files is the site's own (assets/get.js). Italics may lack letters the upright styles have: they do not count.
PICK = """const fs=require("fs"),vm=require("vm"),page={window:{},document:{documentElement:{lang:"mn"},addEventListener(){}},matchMedia:()=>({matches:false})};
vm.runInNewContext(fs.readFileSync("assets/get.js","utf8"),page);const out={},slant=f=>/italic|oblique/i.test(f[0].split("/").pop());
for(const n of fs.readdirSync("data/get").sort()){const f=JSON.parse(fs.readFileSync("data/get/"+n,"utf8")).f;if(!f)continue;
const up=f.filter(x=>!slant(x));out[n.slice(0,-5)]=page.window.MonGet.basics(up.length?up:f).map(x=>x[1])}console.log(JSON.stringify(out))"""


def letters(path):           # the letters of the lists above that a file really draws
    import logging; logging.disable()      # remarks about old fonts
    from fontTools.pens.boundsPen import ControlBoundsPen
    from fontTools.ttLib import TTFont
    f = TTFont(path, lazy=True, fontNumber=0); cmap, glyphs, out = f.getBestCmap() or {}, f.getGlyphSet(), set()
    for c in set(RUSSIAN + MONGOLIAN + "".join(LANGS.values())):
        for ch in (c, c.lower()):
            g = cmap.get(ord(ch))
            if not g or g == ".notdef": continue
            pen = ControlBoundsPen(glyphs); glyphs[g].draw(pen)
            if pen.bounds: out.add(ch)
    return "".join(sorted(out))


def read(path):
    try: return letters(path)
    except Exception as e: return e


def fetch(url, path):        # GitHub's file server and jsDelivr have the same files: they take turns when one refuses
    p = url.split("/"); hosts = [url] + ([f"https://cdn.jsdelivr.net/gh/{p[3]}/{p[4]}@{p[5]}/" + "/".join(p[6:])] if p[2] == "raw.githubusercontent.com" else [])
    for k in range(5):
        try:
            b = urllib.request.urlopen(hosts[k % len(hosts)], timeout=60).read()
            if b[:4] not in (b"\0\1\0\0", b"OTTO", b"true"): raise ValueError("not a font")
            part = path.with_suffix(".part"); part.write_bytes(b); part.replace(path); return None
        except Exception as e:
            err = e; time.sleep(.5 * (k + 1))
    return f"{url}: {err}"


def main(folder):
    fonts = json.loads(subprocess.run(["node", "-e", PICK], cwd=ROOT, check=True, capture_output=True, text=True, encoding="utf-8").stdout)
    cache = Path(folder) / "cache"; cache.mkdir(parents=True, exist_ok=True)
    at = lambda u: cache / hashlib.sha1(u.encode()).hexdigest()
    urls = sorted({u for l in fonts.values() for u in l}); new = [u for u in urls if not at(u).exists()]
    with ThreadPoolExecutor(16) as ex: bad = [e for e in ex.map(lambda u: fetch(u, at(u)), new) if e]
    here = [u for u in urls if at(u).exists()]
    with ProcessPoolExecutor() as ex: has = dict(zip(here, ex.map(read, map(at, here), chunksize=8)))
    bad += [f"{u}: {h}" for u, h in has.items() if isinstance(h, Exception)]

    need = {k: set(RUSSIAN + v + (RUSSIAN + v).lower()) for k, v in LANGS.items()}; groups, left, no_mn = {}, [], []
    for slug, l in fonts.items():
        if not all(isinstance(has.get(u), str) for u in l): left.append(slug); continue
        every = set.intersection(*(set(has[u]) for u in l))
        if not set(MONGOLIAN + MONGOLIAN.lower()) <= every: no_mn.append(slug)
        groups.setdefault(" ".join(k for k in LANGS if need[k] <= every), []).append(slug)
    out = {"files": hashlib.sha1("\n".join(urls).encode()).hexdigest()[:12], "fonts": {k: " ".join(sorted(groups[k])) for k in sorted(groups)}}
    (ROOT / "data/langs.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(new)} files downloaded, {len(here)} read; {len(fonts) - len(left)} of {len(fonts)} fonts checked:",
          ", ".join(f"{k} {sum(len(s) for g, s in groups.items() if k in g.split())}" for k in LANGS))
    if no_mn: print("without Ө ө Ү ү in one of the files:", " ".join(no_mn))
    if left: print("NOT CHECKED:", " ".join(left))
    if bad: print("\n".join(bad)); sys.exit(1)


if __name__ == "__main__":
    if len(sys.argv) != 2: sys.exit("python -X utf8 tools/make_langs.py <folder>")
    main(sys.argv[1])
